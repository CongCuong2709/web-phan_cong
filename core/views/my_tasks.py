"""Màn hình 3: Việc của tôi + Ghi nhật ký 10 giây tại chỗ + Lưu hàng loạt (Đặc tả 7.4 & Rút gọn B.2/B.4)."""

import json
from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from core import policy, rules, services
from core.constants import Level, Priority, Status
from core.dates import today_vn
from core.models import DailyLog, WorkNode
from core.views.helpers import (
    first_error_message,
    htmx_error_response,
    is_htmx,
    json_error,
    redirect_to_user_default,
    set_htmx_toast,
    tag_login_required,
)


@tag_login_required
@require_GET
def my_tasks_view(request):
    user = request.user
    if not policy.can_see_my_tasks_tab(user):
        return redirect_to_user_default(user)

    today = today_vn()
    all_my_tasks = list(
        WorkNode.objects.active()
        .filter(level=Level.TASK, owner=user)
        .select_related("parent", "project", "phase", "department", "owner", "assigned_by")
        .annotate(
            comment_count=Count("comments", distinct=True),
            attachment_count=Count("attachments", distinct=True),
        )
    )
    all_my_tasks.sort(key=rules.task_daily_sort_key)

    todo_tasks = [t for t in all_my_tasks if t.status not in (Status.PENDING_REVIEW, Status.DONE)]
    urgent_today_tasks = [t for t in todo_tasks if rules.is_due_today_or_overdue(t, today)]
    blocked_tasks = [t for t in todo_tasks if rules.needs_support(t)]
    review_tasks = [t for t in all_my_tasks if t.status == Status.PENDING_REVIEW]
    done_tasks = [t for t in all_my_tasks if t.status == Status.DONE]

    active_filter = request.GET.get("filter", "todo")
    if active_filter not in ("todo", "urgent_today", "blocked", "review", "done"):
        active_filter = "todo"
    priority_filter = request.GET.get("priority", "")

    bucket_map = {
        "todo": todo_tasks,
        "urgent_today": urgent_today_tasks,
        "blocked": blocked_tasks,
        "review": review_tasks,
        "done": done_tasks,
    }
    shown_tasks = bucket_map[active_filter]
    if priority_filter:
        shown_tasks = [t for t in shown_tasks if t.priority == priority_filter]

    task_ids = [t.id for t in shown_tasks]
    today_logs_map = {
        dl.task_id: dl
        for dl in DailyLog.objects.filter(task_id__in=task_ids, log_date=today)
    }
    seven_days_ago = today - timedelta(days=7)
    recent_logs_map: dict[int, list[DailyLog]] = {}
    for dl in (
        DailyLog.objects.filter(
            task_id__in=task_ids,
            log_date__lt=today,
            log_date__gte=seven_days_ago,
        )
        .select_related("author")
        .order_by("-log_date")
    ):
        recent_logs_map.setdefault(dl.task_id, []).append(dl)

    task_items = []
    for t in shown_tasks:
        today_log = today_logs_map.get(t.id)
        task_items.append(
            {
                "task": t,
                "is_overdue": rules.is_overdue(t, today),
                "needs_support": rules.needs_support(t),
                "days_left": rules.days_remaining(t, today),
                "is_self_managed": policy.is_self_managed_task(user, t),
                "today_log": today_log,
                "recent_logs": recent_logs_map.get(t.id, []),
            }
        )

    context = {
        "active_tab": "my_tasks",
        "today_iso": today.isoformat(),
        "active_filter": active_filter,
        "priority_filter": priority_filter,
        "priorities": Priority.choices,
        "counts": {
            "todo": len(todo_tasks),
            "urgent_today": len(urgent_today_tasks),
            "blocked": len(blocked_tasks),
            "review": len(review_tasks),
            "done": len(done_tasks),
        },
        "task_items": task_items,
        "open_task_id": request.GET.get("task", ""),
        "open_task_tab": request.GET.get("tab", "comments"),
    }

    if is_htmx(request) and request.GET.get("partial") == "1":
        return render(request, "my_tasks/_content.html", context)
    return render(request, "my_tasks/page.html", context)


@tag_login_required
@require_POST
def save_daily_log_view(request, task_id: int):
    task = get_object_or_404(WorkNode.objects.select_related("parent", "project", "phase"), pk=task_id)
    work_done = request.POST.get("work_done", "")
    result = request.POST.get("result", "")
    issues = request.POST.get("issues", "")
    try:
        progress = int(request.POST.get("progress", task.progress))
    except (TypeError, ValueError):
        return json_error("Giá trị tiến độ không hợp lệ.")

    try:
        log = services.upsert_daily_log(
            request.user,
            task,
            work_done=work_done,
            result=result,
            issues=issues,
            progress=progress,
            request=request,
        )
    except (services.DomainError, PermissionDenied) as exc:
        msg = first_error_message(exc)
        status_code = 403 if isinstance(exc, PermissionDenied) else 400
        if request.headers.get("Accept") == "application/json":
            return json_error(msg, status=status_code)
        return htmx_error_response(msg, status=status_code)

    if request.headers.get("Accept") == "application/json":
        return JsonResponse(
            {
                "ok": True,
                "task_id": task.id,
                "progress": log.progress,
                "log_date": log.log_date.isoformat(),
                "message": f"Đã lưu nhật ký hôm nay cho {task.code} ({log.progress}%).",
            }
        )

    resp = render(request, "partials/_empty.html")
    return set_htmx_toast(
        resp,
        "success",
        f"Đã lưu nhật ký hôm nay cho {task.code} ({log.progress}%).",
        extra_triggers={"tagRefresh": True, "tagDraftSaved": {"taskIds": [task.id]}},
    )


@tag_login_required
@require_POST
def save_daily_logs_batch_view(request):
    """Lưu đồng loạt nhiều bản nháp nhật ký hôm nay — chỉ báo thành công các dòng thực sự đã lưu SQLite."""
    try:
        payload = json.loads(request.body.decode("utf-8"))
        entries = payload.get("entries", [])
    except Exception:
        return json_error("Dữ liệu gửi lên không hợp lệ.")

    saved_ids = []
    errors = []
    for item in entries:
        task_id = item.get("task_id")
        task = WorkNode.objects.select_related("parent", "project", "phase").filter(pk=task_id).first()
        if not task:
            errors.append({"task_id": task_id, "error": "Không tìm thấy đầu việc."})
            continue
        try:
            progress = int(item.get("progress", task.progress))
            services.upsert_daily_log(
                request.user,
                task,
                work_done=item.get("work_done", ""),
                result=item.get("result", ""),
                issues=item.get("issues", ""),
                progress=progress,
                request=request,
            )
            saved_ids.append(task.id)
        except Exception as exc:
            errors.append({"task_id": task_id, "error": first_error_message(exc)})

    return JsonResponse(
        {
            "ok": len(errors) == 0,
            "saved_ids": saved_ids,
            "errors": errors,
        },
        status=200 if saved_ids or not errors else 400,
    )


@tag_login_required
@require_POST
def delete_daily_log_view(request, log_id: int):
    log = get_object_or_404(DailyLog.objects.select_related("task__parent", "task__project", "task__phase"), pk=log_id)
    try:
        services.delete_daily_log(request.user, log, request=request)
    except PermissionDenied as exc:
        return htmx_error_response(first_error_message(exc), status=403)
    resp = render(request, "partials/_empty.html")
    return set_htmx_toast(resp, "success", "Đã xóa bản ghi nhật ký.", extra_triggers={"tagRefresh": True})
