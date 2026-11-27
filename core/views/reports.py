"""Màn hình 4: 3 Phân hệ Báo cáo (Tổng quan, Báo cáo tuần của tôi, Tổng hợp báo cáo tuần — Đặc tả 7.5)."""

from datetime import date, timedelta

from django.core.exceptions import PermissionDenied
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from core import policy, rules, services
from core.constants import Level, Role, Status, WeeklyStatus
from core.dates import format_date_vn, parse_iso_date, today_vn, week_bounds_vn
from core.models import DailyLog, Department, User, WeeklyReport, WeeklyReportItem, WorkNode
from core.views.helpers import (
    first_error_message,
    htmx_error_response,
    is_htmx,
    set_htmx_toast,
    tag_login_required,
)


def _report_subtabs(user: User) -> list[dict]:
    subs = []
    if policy.can_see_overview_report(user):
        subs.append({"key": "overview", "label": "Báo cáo tổng quan", "url": "/reports/overview/"})
    if policy.can_write_weekly_report(user):
        subs.append({"key": "my_weekly", "label": "Báo cáo tuần của tôi", "url": "/reports/my-weekly/"})
    if policy.can_see_weekly_summary(user):
        subs.append({"key": "summary", "label": "Tổng hợp báo cáo tuần", "url": "/reports/summary/"})
    return subs


@tag_login_required
@require_GET
def reports_index_view(request):
    if policy.can_see_overview_report(request.user):
        return redirect("/reports/overview/")
    return redirect("/reports/my-weekly/")


@tag_login_required
@require_GET
def overview_report_view(request):
    user = request.user
    if not policy.can_see_overview_report(user):
        return redirect("/reports/my-weekly/")

    today = today_vn()
    is_company_scope = user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR)
    active_nodes = list(policy.visible_nodes_queryset(user, include_archived=False))

    projects = [n for n in active_nodes if n.level == Level.PROJECT]
    phases = [n for n in active_nodes if n.level == Level.PHASE]
    categories = [n for n in active_nodes if n.level == Level.CATEGORY]
    tasks = [n for n in active_nodes if n.level == Level.TASK]

    t1_avg = round(sum(p.progress for p in projects) / len(projects)) if projects else 0
    t3_on_time = sum(1 for c in categories if not rules.is_overdue(c, today))
    support_total = sum(1 for n in active_nodes if rules.needs_support(n))

    # Danh sách "Cần chú ý": quét cả 4 tầng chưa Đã xong (Vướng mắc > Quá hạn > Chậm kế hoạch >= 10%)
    attention_items = []
    for n in active_nodes:
        if n.status == Status.DONE:
            continue
        if rules.needs_support(n):
            attention_items.append(
                {
                    "node": n,
                    "severity": 1,
                    "metric": 9999,
                    "reason": "Vướng mắc",
                    "badge_cls": "badge-error badge-soft",
                    "detail": n.blocker_note or n.bottleneck_alert or "Đang vướng",
                }
            )
        elif (
            user.role in (Role.BOARD, Role.ADMIN)
            and n.status == Status.PENDING_REVIEW
            and policy.is_board_assigned_task(n)
        ):
            attention_items.append(
                {
                    "node": n,
                    "severity": 1.5,
                    "metric": 9998,
                    "reason": "Chờ HĐQT duyệt",
                    "badge_cls": "badge-warning badge-soft",
                    "detail": f"{n.owner.full_name} đã báo xong",
                }
            )
        elif rules.is_overdue(n, today):
            late = abs(rules.days_remaining(n, today) or 0)
            attention_items.append(
                {
                    "node": n,
                    "severity": 2,
                    "metric": late,
                    "reason": f"Quá hạn {late} ngày",
                    "badge_cls": "badge-error badge-soft",
                    "detail": f"Hạn {format_date_vn(n.due_date)} · {n.progress}%",
                }
            )
        else:
            lag = rules.schedule_lag(n, today)
            if lag is not None and lag >= 10:
                planned = rules.planned_progress(n.start_date, n.due_date, today)
                attention_items.append(
                    {
                        "node": n,
                        "severity": 3,
                        "metric": lag,
                        "reason": f"Chậm {lag} điểm %",
                        "badge_cls": "badge-warning badge-soft",
                        "detail": f"Thực tế {n.progress}% · Kế hoạch {planned}%",
                    }
                )

    attention_items.sort(key=lambda x: (x["severity"], -x["metric"], x["node"].level, x["node"].code))
    show_all_attention = request.GET.get("all_attention") == "1"
    attention_shown = attention_items if show_all_attention else attention_items[:10]

    # Tiến độ Dự án & Giai đoạn kèm vạch mốc tiến độ kế hoạch (%)
    phases_by_project: dict[int, list] = {}
    for ph in sorted(phases, key=lambda x: x.code):
        planned = rules.planned_progress(ph.start_date, ph.due_date, today)
        lag = rules.schedule_lag(ph, today)
        phases_by_project.setdefault(ph.parent_id, []).append(
            {"node": ph, "planned": planned, "lag": lag, "is_lagging": lag is not None and lag >= 10}
        )

    project_progress_rows = []
    for pr in sorted(projects, key=lambda x: x.code):
        planned = rules.planned_progress(pr.start_date, pr.due_date, today)
        lag = rules.schedule_lag(pr, today)
        project_progress_rows.append(
            {
                "node": pr,
                "planned": planned,
                "lag": lag,
                "is_lagging": lag is not None and lag >= 10,
                "phases": phases_by_project.get(pr.id, []),
            }
        )

    # Thống kê Phòng ban (toàn công ty) & Phân bổ tải việc thành viên (Đặc tả 5.4.4 & 7.5A)
    current_monday, _ = week_bounds_vn(today)
    submitted_user_ids = set(
        WeeklyReport.objects.filter(week_start=current_monday).values_list("user_id", flat=True)
    )

    dept_stats = []
    member_workload_rows = []
    if is_company_scope:
        all_depts = list(Department.objects.prefetch_related("user_departments__user").all())
        for dept in all_depts:
            dept_tasks = [t for t in tasks if t.department_id == dept.id]
            open_n = sum(1 for t in dept_tasks if t.status != Status.DONE)
            overdue_n = sum(1 for t in dept_tasks if rules.is_overdue(t, today))
            support_n = sum(1 for t in dept_tasks if rules.needs_support(t))

            # Thành viên thuộc diện viết báo cáo tuần trong phòng này
            weekly_eligible = [
                ud.user
                for ud in dept.user_departments.all()
                if ud.user.is_active and ud.user.role == Role.EMPLOYEE
            ]
            submitted_n = sum(1 for u in weekly_eligible if u.id in submitted_user_ids)
            missing_names = [u.full_name for u in weekly_eligible if u.id not in submitted_user_ids]

            # Tải việc thành viên trong phòng (Điều hành kiêm Trưởng phòng chỉ tính trong phòng làm trưởng!)
            members_in_dept = []
            for ud in dept.user_departments.all():
                u = ud.user
                if not u.is_active:
                    continue
                if u.role in (Role.BOARD, Role.ADMIN):
                    continue
                if u.role == Role.DIRECTOR and not ud.is_head:
                    continue
                u_tasks = [t for t in dept_tasks if t.owner_id == u.id]
                members_in_dept.append(
                    {
                        "user": u,
                        "total": len(u_tasks),
                        "open": sum(1 for t in u_tasks if t.status != Status.DONE),
                        "overdue": sum(1 for t in u_tasks if rules.is_overdue(t, today)),
                        "support": sum(1 for t in u_tasks if rules.needs_support(t)),
                    }
                )
            members_in_dept.sort(key=lambda m: (-m["overdue"], -m["support"], -m["open"], m["user"].full_name))

            dept_stats.append(
                {
                    "dept": dept,
                    "open": open_n,
                    "overdue": overdue_n,
                    "support": support_n,
                    "weekly_total": len(weekly_eligible),
                    "weekly_submitted": submitted_n,
                    "missing_names": missing_names,
                    "members": members_in_dept,
                }
            )
        dept_stats.sort(key=lambda d: (-d["overdue"], -d["support"], -d["open"], d["dept"].sort_order))
    else:
        # Trưởng phòng cấp nhân viên: phân bổ tải việc trong phòng mình làm trưởng
        dept_members = list(policy.visible_directory_users(user))
        dept_tasks = [t for t in tasks if t.department_id in user.head_department_ids]
        raw_rows = []
        for u in dept_members:
            if u.role == Role.DIRECTOR and not (u.head_department_ids & user.head_department_ids):
                continue
            if u.role in (Role.BOARD, Role.ADMIN):
                continue
            u_tasks = [t for t in dept_tasks if t.owner_id == u.id]
            raw_rows.append(
                {
                    "user": u,
                    "total": len(u_tasks),
                    "open": sum(1 for t in u_tasks if t.status != Status.DONE),
                    "overdue": sum(1 for t in u_tasks if rules.is_overdue(t, today)),
                    "support": sum(1 for t in u_tasks if rules.needs_support(t)),
                }
            )
        max_open = max((r["open"] for r in raw_rows), default=1) or 1
        for r in raw_rows:
            r["bar_pct"] = round((r["open"] / max_open) * 100) if r["open"] else 0
        member_workload_rows = sorted(raw_rows, key=lambda r: (-r["overdue"], -r["support"], -r["open"], r["user"].full_name))

    # Hoạt động nhân viên hôm nay (Nhật ký hằng ngày hôm nay)
    today_logs_qs = (
        DailyLog.objects.filter(log_date=today, task_id__in=[t.id for t in tasks])
        .select_related("task__department", "author")
        .order_by("task__department__sort_order", "-updated_at")
    )
    today_logs_by_dept = []
    grouped: dict[str, list[DailyLog]] = {}
    for dl in today_logs_qs:
        dname = dl.task.department.name if dl.task.department_id else "Khác"
        grouped.setdefault(dname, []).append(dl)
    for dname, logs in grouped.items():
        today_logs_by_dept.append({"dept_name": dname, "logs": logs})

    context = {
        "active_tab": "reports",
        "report_subtabs": _report_subtabs(user),
        "active_sub": "overview",
        "is_company_scope": is_company_scope,
        "t1_count": len(projects),
        "t1_avg": t1_avg,
        "t2_count": len(phases),
        "t3_on_time": t3_on_time,
        "t3_total": len(categories),
        "support_total": support_total,
        "attention_items": attention_shown,
        "attention_total": len(attention_items),
        "show_all_attention": show_all_attention,
        "project_progress_rows": project_progress_rows,
        "dept_stats": dept_stats,
        "member_workload_rows": member_workload_rows,
        "today_logs_by_dept": today_logs_by_dept,
        "today_logs_count": sum(len(g["logs"]) for g in today_logs_by_dept),
        "open_task_id": request.GET.get("task", ""),
    }
    return render(request, "reports/overview.html", context)


@tag_login_required
@require_http_methods(["GET", "POST"])
def my_weekly_report_view(request):
    user = request.user
    if not policy.can_write_weekly_report(user):
        return redirect("/reports/overview/")

    today = today_vn()
    current_monday, current_sunday = week_bounds_vn(today)

    raw_week = request.POST.get("week_start") or request.GET.get("week")
    try:
        target_date = parse_iso_date(raw_week) or current_monday
    except ValueError:
        target_date = current_monday

    week_start, week_end = week_bounds_vn(target_date)
    if week_start > current_monday:
        week_start, week_end = current_monday, current_sunday

    is_current_week = week_start == current_monday
    is_read_only = not is_current_week

    if request.method == "POST":
        names = request.POST.getlist("task_name")
        results = request.POST.getlist("result")
        statuses = request.POST.getlist("status")
        issues_list = request.POST.getlist("issues")
        row_count = max(len(names), len(results), len(statuses), len(issues_list))
        items_data = []
        for idx in range(row_count):
            items_data.append(
                {
                    "task_name": names[idx] if idx < len(names) else "",
                    "result": results[idx] if idx < len(results) else "",
                    "status": statuses[idx] if idx < len(statuses) else WeeklyStatus.NOT_STARTED,
                    "issues": issues_list[idx] if idx < len(issues_list) else "",
                }
            )
        try:
            saved = services.save_weekly_report(
                user, week_start=week_start, items_data=items_data, request=request
            )
        except (services.DomainError, PermissionDenied) as exc:
            return htmx_error_response(
                first_error_message(exc),
                status=403 if isinstance(exc, PermissionDenied) else 400,
            )

        msg = "Đã lưu báo cáo tuần hiện tại." if saved else "Đã xóa báo cáo trống của tuần hiện tại."
        if is_htmx(request):
            resp = render(request, "partials/_empty.html")
            return set_htmx_toast(resp, "success", msg, extra_triggers={"tagWeeklySaved": True})
        return redirect(f"/reports/my-weekly/?week={week_start.isoformat()}&saved=1")

    report = (
        WeeklyReport.objects.filter(user=user, week_start=week_start)
        .prefetch_related("items")
        .first()
    )
    items = list(report.items.all()) if report else []

    # Lịch sử tối đa 26 tuần gần nhất thực sự có dữ liệu (Đặc tả 7.5B)
    history_reports = list(
        WeeklyReport.objects.filter(user=user)
        .prefetch_related("items")
        .order_by("-week_start")[:26]
    )
    history_list = []
    for hr in history_reports:
        h_items = list(hr.items.all())
        issue_cnt = sum(1 for it in h_items if it.status == WeeklyStatus.BLOCKED or bool(it.issues.strip()))
        history_list.append(
            {
                "week_start": hr.week_start,
                "week_end": hr.week_end,
                "item_count": len(h_items),
                "issue_count": issue_cnt,
            }
        )

    prev_week = week_start - timedelta(days=7)
    next_week = week_start + timedelta(days=7)

    context = {
        "active_tab": "reports",
        "report_subtabs": _report_subtabs(user),
        "active_sub": "my_weekly",
        "week_start": week_start,
        "week_end": week_end,
        "prev_week": prev_week,
        "next_week": next_week if next_week <= current_monday else None,
        "is_current_week": is_current_week,
        "is_read_only": is_read_only,
        "report": report,
        "items": items,
        "weekly_statuses": WeeklyStatus.choices,
        "history_list": history_list,
        "saved_flag": request.GET.get("saved") == "1",
    }
    return render(request, "reports/my_weekly.html", context)


@tag_login_required
@require_GET
def weekly_summary_view(request):
    user = request.user
    if not policy.can_see_weekly_summary(user):
        return redirect("/reports/my-weekly/")

    today = today_vn()
    current_monday, _ = week_bounds_vn(today)
    try:
        target_date = parse_iso_date(request.GET.get("week")) or current_monday
    except ValueError:
        target_date = current_monday
    week_start, week_end = week_bounds_vn(target_date)
    if week_start > current_monday:
        week_start, week_end = week_bounds_vn(current_monday)

    target_users = list(policy.weekly_report_target_users(user).order_by("full_name"))
    reports_map = {
        r.user_id: r
        for r in WeeklyReport.objects.filter(
            user_id__in=[u.id for u in target_users],
            week_start=week_start,
        ).prefetch_related("items")
    }

    rows = []
    submitted_count = 0
    total_issues = 0
    for idx, u in enumerate(target_users, start=1):
        rep = reports_map.get(u.id)
        if rep:
            items = list(rep.items.all())
            issue_cnt = sum(
                1 for it in items if it.status == WeeklyStatus.BLOCKED or bool((it.issues or "").strip())
            )
            submitted_count += 1
            total_issues += issue_cnt
            rows.append(
                {
                    "stt": idx,
                    "user": u,
                    "submitted": True,
                    "item_count": len(items),
                    "issue_count": issue_cnt,
                    "updated_at": rep.updated_at,
                }
            )
        else:
            rows.append(
                {
                    "stt": idx,
                    "user": u,
                    "submitted": False,
                    "item_count": 0,
                    "issue_count": 0,
                    "updated_at": None,
                }
            )

    prev_week = week_start - timedelta(days=7)
    next_week = week_start + timedelta(days=7)

    context = {
        "active_tab": "reports",
        "report_subtabs": _report_subtabs(user),
        "active_sub": "summary",
        "week_start": week_start,
        "week_end": week_end,
        "prev_week": prev_week,
        "next_week": next_week if next_week <= current_monday else None,
        "rows": rows,
        "total_users": len(target_users),
        "submitted_count": submitted_count,
        "unsubmitted_count": len(target_users) - submitted_count,
        "total_issues": total_issues,
    }
    return render(request, "reports/summary_weekly.html", context)


@tag_login_required
@require_GET
def weekly_detail_readonly_view(request, target_user_id: int):
    viewer = request.user
    author = get_object_or_404(User, pk=target_user_id)
    if not policy.can_view_weekly_report(viewer, author):
        return redirect("/reports/summary/")

    today = today_vn()
    current_monday, _ = week_bounds_vn(today)
    try:
        target_date = parse_iso_date(request.GET.get("week")) or current_monday
    except ValueError:
        target_date = current_monday
    week_start, week_end = week_bounds_vn(target_date)
    if week_start > current_monday:
        week_start, week_end = week_bounds_vn(current_monday)

    report = (
        WeeklyReport.objects.filter(user=author, week_start=week_start)
        .prefetch_related("items")
        .first()
    )

    return render(
        request,
        "reports/detail_weekly.html",
        {
            "active_tab": "reports",
            "report_subtabs": _report_subtabs(viewer),
            "active_sub": "summary",
            "author": author,
            "week_start": week_start,
            "week_end": week_end,
            "report": report,
            "items": list(report.items.all()) if report else [],
        },
    )
