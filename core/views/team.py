"""Màn hình 2: Giao việc nhóm + Hộp Cần bạn xử lý + Chuông điều hành (Đặc tả 7.3 & Rút gọn A.4)."""

from django.db.models import Count, Q
from django.shortcuts import render
from django.views.decorators.http import require_GET

from core import policy, rules
from core.constants import CommentType, Priority, Status
from core.dates import today_vn
from core.models import TaskComment
from core.views.helpers import is_htmx, redirect_to_user_default, tag_login_required


@tag_login_required
@require_GET
def bell_badge_partial(request):
    """Endpoint HTMX polling nhẹ 60s cho nút Chuông & huy hiệu đỏ tab Giao việc nhóm."""
    user = request.user
    can_team = policy.can_see_team_tab(user)
    count = 0
    if can_team:
        count = policy.visible_team_tasks_queryset(user).filter(rules.needs_support_q()).count()
    return render(
        request,
        "partials/_bell.html",
        {"nav_can_team": can_team, "nav_support_count": count},
    )


@tag_login_required
@require_GET
def team_view(request):
    user = request.user
    if not policy.can_see_team_tab(user):
        return redirect_to_user_default(user)

    today = today_vn()
    all_tasks = list(policy.visible_team_tasks_queryset(user))
    task_ids = [t.id for t in all_tasks]

    # Đếm số tin vướng mắc chưa xử lý trên từng đầu việc
    unresolved_map = dict(
        TaskComment.objects.filter(
            task_id__in=task_ids,
            comment_type=CommentType.BLOCKER,
            is_resolved=False,
        )
        .values("task_id")
        .annotate(c=Count("id"))
        .values_list("task_id", "c")
    )

    # Tóm tắt số liệu thực đầu trang
    open_count = sum(1 for t in all_tasks if t.status != Status.DONE)
    overdue_count = sum(1 for t in all_tasks if rules.is_overdue(t, today))
    pending_count = sum(1 for t in all_tasks if t.status == Status.PENDING_REVIEW)
    support_count = sum(1 for t in all_tasks if rules.needs_support(t))

    # Hộp "Cần bạn xử lý": mỗi đầu việc xuất hiện DUY NHẤT 1 lần theo thứ tự Vướng mắc -> Chờ duyệt -> Quá hạn
    # Chỉ đưa Vướng mắc / Chờ duyệt mà người xem thực sự có quyền duyệt/gỡ (tránh TP tự duyệt việc HĐQT giao!)
    seen_ids = set()
    inbox_items = []
    for t in sorted(
        [x for x in all_tasks if rules.needs_support(x) and policy.can_review_or_unblock_task(user, x)],
        key=rules.task_daily_sort_key,
    ):
        seen_ids.add(t.id)
        inbox_items.append(
            {
                "kind": "blocker",
                "task": t,
                "unresolved_count": unresolved_map.get(t.id, 0),
                "late_days": abs(rules.days_remaining(t, today) or 0) if rules.is_overdue(t, today) else 0,
            }
        )
    for t in sorted(
        [
            x
            for x in all_tasks
            if x.id not in seen_ids
            and x.status == Status.PENDING_REVIEW
            and policy.can_review_or_unblock_task(user, x)
        ],
        key=rules.task_daily_sort_key,
    ):
        seen_ids.add(t.id)
        inbox_items.append({"kind": "review", "task": t, "unresolved_count": 0, "late_days": 0})
    for t in sorted(
        [x for x in all_tasks if x.id not in seen_ids and rules.is_overdue(x, today)],
        key=rules.task_daily_sort_key,
    ):
        seen_ids.add(t.id)
        inbox_items.append(
            {
                "kind": "overdue",
                "task": t,
                "unresolved_count": 0,
                "late_days": abs(rules.days_remaining(t, today) or 0),
            }
        )

    # Bộ lọc rút gọn (A.4): 3 nút chính (open | all | done) + dropdown chi tiết
    quick_tab = request.GET.get("quick", "open")
    if quick_tab not in ("open", "all", "done"):
        quick_tab = "open"
    detail_status = request.GET.get("status", "")
    member_id = request.GET.get("member", "")
    priority_filter = request.GET.get("priority", "")
    search_q = (request.GET.get("q") or "").strip()
    sort_by = request.GET.get("sort", "due")
    if sort_by not in ("due", "owner", "status", "progress"):
        sort_by = "due"

    filtered = []
    for t in all_tasks:
        if quick_tab == "open" and t.status == Status.DONE:
            continue
        if quick_tab == "done" and t.status != Status.DONE:
            continue
        if detail_status == "support" and not rules.needs_support(t):
            continue
        if detail_status and detail_status != "support" and t.status != detail_status:
            continue
        if member_id and str(t.owner_id) != str(member_id):
            continue
        if priority_filter and t.priority != priority_filter:
            continue
        if search_q:
            ql = search_q.lower()
            haystack = " ".join(
                [
                    t.code or "",
                    t.title or "",
                    t.parent.title if t.parent_id else "",
                    t.owner.full_name if t.owner_id else "",
                ]
            ).lower()
            if ql not in haystack:
                continue
        filtered.append(t)

    filtered.sort(key=lambda x: rules.team_sort_key(x, sort_by))

    # Danh sách thành viên kèm số việc mở / quá hạn cho dropdown lọc
    member_stats = {}
    for t in all_tasks:
        if not t.owner_id:
            continue
        st = member_stats.setdefault(
            t.owner_id,
            {"id": t.owner_id, "name": t.owner.full_name, "open": 0, "overdue": 0},
        )
        if t.status != Status.DONE:
            st["open"] += 1
        if rules.is_overdue(t, today):
            st["overdue"] += 1
    members = sorted(member_stats.values(), key=lambda m: m["name"].lower())

    task_rows = [
        {
            "task": t,
            "is_overdue": rules.is_overdue(t, today),
            "needs_support": rules.needs_support(t),
            "days_left": rules.days_remaining(t, today),
        }
        for t in filtered
    ]

    context = {
        "active_tab": "team",
        "open_count": open_count,
        "overdue_count": overdue_count,
        "pending_count": pending_count,
        "support_count": support_count,
        "inbox_items": inbox_items,
        "task_rows": task_rows,
        "members": members,
        "quick_tab": quick_tab,
        "detail_status": detail_status,
        "member_id": member_id,
        "priority_filter": priority_filter,
        "search_q": search_q,
        "sort_by": sort_by,
        "priorities": Priority.choices,
        "statuses": [
            ("support", "Có vướng mắc"),
            (Status.NOT_STARTED, Status.NOT_STARTED.label),
            (Status.IN_PROGRESS, Status.IN_PROGRESS.label),
            (Status.PENDING_REVIEW, Status.PENDING_REVIEW.label),
            (Status.BLOCKED, Status.BLOCKED.label),
            (Status.DONE, Status.DONE.label),
        ],
        "open_task_id": request.GET.get("task", ""),
        "open_task_tab": request.GET.get("tab", "comments"),
    }

    if is_htmx(request) and request.GET.get("partial") == "1":
        return render(request, "team/_content.html", context)
    return render(request, "team/page.html", context)
