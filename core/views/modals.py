"""Hộp thoại Tạo/Giao việc thông minh & Hộp thoại Chi tiết 2 cột (Đặc tả Phần 8)."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from core import policy, rules, services
from core.constants import CommentType, Level, Priority, Role, Status
from core.dates import parse_iso_date, today_vn
from core.models import AuditLog, DailyLog, Department, User, WorkNode
from core.views.helpers import (
    first_error_message,
    htmx_error_response,
    set_htmx_toast,
    tag_login_required,
)


def _eligible_parents(user: User, level: int) -> list[WorkNode]:
    if level == Level.PROJECT:
        return []
    qs = WorkNode.objects.active().filter(level=level - 1).select_related("project", "phase", "department", "owner")
    if user.role == Role.ADMIN:
        return list(qs.order_by("code"))
    if user.role == Role.BOARD and level in (Level.CATEGORY, Level.TASK):
        return list(qs.order_by("code"))
    if level == Level.PHASE:
        return list(qs.filter(owner=user).order_by("code"))
    if level == Level.CATEGORY:
        return list(qs.filter(project__owner=user).order_by("code"))
    if level == Level.TASK:
        return list(
            qs.filter(owner=user, department_id__in=user.head_department_ids).order_by("code")
        )
    return []


def _eligible_owners_and_depts(level: int, parent: WorkNode | None, selected_owner_id: str | None = None, actor: User | None = None):
    if level == Level.PROJECT:
        owners = list(User.objects.filter(is_active=True, role=Role.DIRECTOR).order_by("full_name"))
        return owners, []
    if level == Level.PHASE:
        owners = [parent.owner] if parent else []
        return owners, []
    if level == Level.CATEGORY:
        owners = list(
            User.objects.filter(is_active=True, user_departments__is_head=True)
            .distinct()
            .prefetch_related("user_departments__department")
            .order_by("full_name")
        )
        selected_owner = next((o for o in owners if str(o.id) == str(selected_owner_id)), owners[0] if owners else None)
        if selected_owner:
            depts = [m.department for m in selected_owner._memberships() if m.is_head]
        else:
            depts = list(Department.objects.all())
        return owners, depts
    if level == Level.TASK and parent and parent.department_id:
        if actor and actor.role == Role.BOARD:
            # HĐQT chỉ giao đầu việc trực tiếp cho đúng Trưởng phòng của phòng ban đó (không giao vượt cấp xuống nhân viên)
            owners = list(
                User.objects.filter(
                    is_active=True,
                    user_departments__department_id=parent.department_id,
                    user_departments__is_head=True,
                )
                .distinct()
                .order_by("full_name")
            )
            return owners, [parent.department]
        owners = list(
            User.objects.filter(is_active=True)
            .filter(Q(pk=parent.owner_id) | Q(user_departments__department_id=parent.department_id))
            .distinct()
            .order_by("full_name")
        )
        return owners, [parent.department]
    return [], []


def _suggest_clamped_dates(parent: WorkNode | None) -> tuple[str, str]:
    today = today_vn()
    s = today
    e = today + timedelta(days=7)
    if parent:
        if parent.start_date and s < parent.start_date:
            s = parent.start_date
        if parent.due_date and s > parent.due_date:
            s = parent.due_date
        if parent.due_date and e > parent.due_date:
            e = parent.due_date
        if e < s:
            e = s
    return s.isoformat(), e.isoformat()


@tag_login_required
@require_GET
def create_modal_view(request):
    user = request.user
    mode = request.GET.get("mode", "plan")  # plan | assign
    allowed_levels = policy.creatable_levels(user)
    if mode == "assign":
        allowed_levels = [Level.TASK] if Level.TASK in allowed_levels else []

    if not allowed_levels:
        return htmx_error_response("Vai trò của bạn không có quyền tạo mục công việc mới.", status=403)

    try:
        selected_level = int(request.GET.get("level", allowed_levels[0]))
    except ValueError:
        selected_level = allowed_levels[0]
    if selected_level not in allowed_levels:
        selected_level = allowed_levels[0]

    parents = _eligible_parents(user, selected_level)
    req_parent_id = request.GET.get("parent_id", "")
    selected_parent = next((p for p in parents if str(p.id) == str(req_parent_id)), parents[0] if parents else None)

    req_owner_id = request.GET.get("owner_id", "")
    owners, depts = _eligible_owners_and_depts(selected_level, selected_parent, req_owner_id, actor=user)

    suggested_code = services.suggest_next_code(selected_level, selected_parent)
    suggested_start, suggested_due = _suggest_clamped_dates(selected_parent)

    level_choices = [(lv, Level(lv).label) for lv in allowed_levels]

    return render(
        request,
        "modals/_create_modal.html",
        {
            "mode": mode,
            "level_choices": level_choices,
            "selected_level": selected_level,
            "parents": parents,
            "selected_parent": selected_parent,
            "owners": owners,
            "selected_owner_id": str(req_owner_id or (owners[0].id if owners else "")),
            "depts": depts,
            "suggested_code": suggested_code,
            "suggested_start": suggested_start,
            "suggested_due": suggested_due,
            "priorities": Priority.choices,
        },
    )


@tag_login_required
@require_POST
def create_node_submit_view(request):
    user = request.user
    try:
        level = int(request.POST.get("level", 0))
    except ValueError:
        return htmx_error_response("Tầng công việc không hợp lệ.")

    parent_id = request.POST.get("parent_id")
    parent = None
    if level > Level.PROJECT:
        if not parent_id:
            return htmx_error_response("Vui lòng chọn mục cha hợp lệ.")
        parent = WorkNode.objects.select_related("project", "phase", "department", "owner").filter(pk=parent_id).first()
        if not parent:
            return htmx_error_response("Không tìm thấy mục cha đã chọn.")

    owner = None
    owner_id = request.POST.get("owner_id")
    if owner_id:
        owner = User.objects.filter(pk=owner_id).first()

    department = None
    dept_id = request.POST.get("department_id")
    if dept_id:
        department = Department.objects.filter(pk=dept_id).first()
    elif level == Level.CATEGORY and owner:
        # Nếu Trưởng phòng chỉ đứng đầu đúng 1 phòng, tự chọn phòng đó
        head_depts = [m.department for m in owner._memberships() if m.is_head]
        if len(head_depts) == 1:
            department = head_depts[0]

    try:
        start_date = parse_iso_date(request.POST.get("start_date"))
        due_date = parse_iso_date(request.POST.get("due_date"))
    except ValueError:
        return htmx_error_response("Định dạng ngày không hợp lệ.")

    uploaded_files = request.FILES.getlist("files")

    try:
        node = services.create_node(
            user,
            level=level,
            parent=parent,
            code=request.POST.get("code", ""),
            title=request.POST.get("title", ""),
            description=request.POST.get("description", ""),
            owner=owner,
            department=department,
            start_date=start_date,
            due_date=due_date,
            priority=request.POST.get("priority", Priority.NORMAL),
            exec_note=request.POST.get("exec_note", ""),
            bottleneck_alert=request.POST.get("bottleneck_alert", ""),
            uploaded_files=uploaded_files,
            request=request,
        )
    except (services.DomainError, PermissionDenied) as exc:
        return htmx_error_response(first_error_message(exc), status=403 if isinstance(exc, PermissionDenied) else 400)

    resp = HttpResponse("")
    return set_htmx_toast(
        resp,
        "success",
        f"Đã tạo {node.get_level_display()} {node.code}.",
        extra_triggers={"tagCloseModal": "createDialog", "tagRefresh": True},
    )


def _build_detail_history_and_milestones(user: User, node: WorkNode, show_all_history: bool = False):
    """
    Tổng hợp 4 mốc thời gian thực & dòng thời gian Lịch sử (chỉ gồm Trạng thái, Hệ thống, Vướng mắc & Nhật ký hằng ngày).
    Tách rạch ròi với Tab Trao đổi (không kéo tin Ghi chú chat thường sang Tab Lịch sử).
    """
    from core.dates import VN_TZ, format_date_vn, format_datetime_vn, today_vn

    milestones = {
        "assigned": node.created_at,
        "started": None,
        "submitted": None,
        "completed": None,
    }
    if not policy.can_view_node_audit_logs(user, node):
        return milestones, [], 0

    events = []
    # 1. Đọc 4 mốc thực & sự kiện trạng thái/hệ thống từ AuditLog (theo thứ tự thời gian tăng dần để chốt mốc chính xác)
    audit_rows = list(
        AuditLog.objects.filter(entity_type="work_node", entity_id=str(node.id))
        .select_related("actor")
        .order_by("created_at", "id")
    )
    for al in audit_rows:
        after_status = (al.after_data or {}).get("status") if isinstance(al.after_data, dict) else None
        if after_status == Status.IN_PROGRESS and milestones["started"] is None:
            milestones["started"] = al.created_at
        if after_status == Status.PENDING_REVIEW:
            milestones["submitted"] = al.created_at
        if after_status == Status.DONE or al.action in ("approve", "accept"):
            milestones["completed"] = al.created_at

        # Tách rạch ròi: bỏ comment chat thường (thuộc tab Trao đổi) và daily_log (đã render chi tiết từ DailyLog bên dưới)
        if al.action in ("comment", "daily_log"):
            continue

        if al.action in ("blocker_reported", "unblock"):
            cat = "blocker"
            title = "Báo vướng mắc" if al.action == "blocker_reported" else "Gỡ vướng mắc"
        elif al.action in ("status_change", "approve", "reject", "accept", "archive", "restore"):
            cat = "status"
            title_map = {
                "status_change": "Đổi trạng thái",
                "approve": "Duyệt hoàn thành",
                "reject": "Trả về làm lại",
                "accept": "Nghiệm thu",
                "archive": "Lưu trữ",
                "restore": "Khôi phục lưu trữ",
            }
            title = title_map.get(al.action, "Trạng thái")
        else:
            cat = "system"
            title_map = {
                "create": "Khởi tạo",
                "update": "Cập nhật thông tin",
                "attachment_add": "Đính kèm tệp giao việc",
                "attachment_delete": "Xóa tệp giao việc",
                "daily_log_delete": "Xóa nhật ký",
            }
            title = title_map.get(al.action, "Hệ thống")

        events.append(
            {
                "dt": al.created_at,
                "category": cat,
                "title": title,
                "body": al.summary,
                "actor": al.actor.full_name if al.actor else (al.actor_username or "Hệ thống"),
            }
        )

    # 2. Gộp Nhật ký hằng ngày (tiến độ thực tế) vào dòng thời gian Lịch sử
    if node.level == Level.TASK:
        for dl in node.daily_logs.select_related("author").order_by("-updated_at"):
            body = dl.work_done
            if dl.result:
                body += f" · KQ: {dl.result}"
            if dl.issues:
                body += f" · Vướng: {dl.issues}"
            events.append(
                {
                    "dt": dl.updated_at,
                    "category": "log",
                    "title": f"Nhật ký ngày {format_date_vn(dl.log_date)} ({dl.progress}%)",
                    "body": body,
                    "actor": dl.author.full_name if dl.author else "Hệ thống",
                }
            )

    events.sort(key=lambda e: e["dt"], reverse=True)
    total_events = len(events)

    if not show_all_history:
        cutoff = today_vn() - timedelta(days=7)
        recent = [e for e in events if e["dt"].astimezone(VN_TZ).date() >= cutoff]
        events = recent if recent else events[:15]

    grouped = []
    bucket_map: dict[str, list] = {}
    for ev in events:
        d_label = format_datetime_vn(ev["dt"])[:10]
        t_label = format_datetime_vn(ev["dt"])[11:]
        ev["time_hm"] = t_label
        if d_label not in bucket_map:
            bucket_map[d_label] = []
            grouped.append({"date_label": d_label, "events": bucket_map[d_label]})
        bucket_map[d_label].append(ev)

    return milestones, grouped, total_events


def _render_detail_context(
    request,
    node: WorkNode,
    *,
    tab: str = "comments",
    edit_mode: bool = False,
    inline_action: str = "",
    show_all_history: bool = False,
):
    user = request.user
    today = today_vn()
    assignment_files = list(
        node.attachments.filter(comment__isnull=True).select_related("uploaded_by")
    )
    for att in assignment_files:
        att.can_delete = policy.can_delete_attachment(user, att)

    comments = []
    blocker_total = 0
    blocker_unresolved = 0
    if node.level == Level.TASK:
        comments = list(
            node.comments.select_related("author", "resolved_by").prefetch_related("attachments")
        )
        blocker_total = sum(1 for c in comments if c.comment_type == CommentType.BLOCKER)
        blocker_unresolved = sum(1 for c in comments if c.comment_type == CommentType.BLOCKER and not c.is_resolved)

    milestones, history_groups, history_total = _build_detail_history_and_milestones(
        user, node, show_all_history=show_all_history
    )

    total_children, undone_children = (
        services.count_undone_active_children(node) if node.level < Level.TASK else (0, 0)
    )

    # Danh sách chủ sở hữu hợp lệ khi sửa
    edit_owners = []
    edit_depts = []
    can_change_dept = False
    if edit_mode and policy.can_edit_node(user, node):
        edit_owners, edit_depts = _eligible_owners_and_depts(node.level, node.parent, str(node.owner_id), actor=user)
        if node.level == Level.CATEGORY:
            can_change_dept = not node.children.exists()
            if can_change_dept:
                edit_depts = list(Department.objects.all())

    # Trạng thái được phép chọn trong form sửa (không cho đổi tay sang Đã xong ở T1-T3, không đổi từ Đã xong)
    editable_statuses = []
    if node.status != Status.DONE:
        allowed_next = set(services.ALLOWED_STATUS_TRANSITIONS.get(node.status, set()))
        if node.level < Level.TASK:
            allowed_next.discard(Status.DONE)
            allowed_next.discard(Status.PENDING_REVIEW)
        else:
            allowed_next.discard(Status.DONE)
        candidates = [node.status] + [s for s in Status.values if s in allowed_next]
        editable_statuses = [(s, Status(s).label) for s in candidates]

    days_left = rules.days_remaining(node, today)
    overdue_flag = rules.is_overdue(node, today)
    late_days = abs(days_left) if (overdue_flag and days_left is not None) else 0

    return {
        "node": node,
        "tab": tab,
        "edit_mode": edit_mode,
        "inline_action": inline_action,
        "show_all_history": show_all_history,
        "assignment_files": assignment_files,
        "comments": comments,
        "blocker_total": blocker_total,
        "blocker_unresolved": blocker_unresolved,
        "milestones": milestones,
        "history_groups": history_groups,
        "history_total": history_total,
        "is_overdue": overdue_flag,
        "late_days": late_days,
        "needs_support": rules.needs_support(node),
        "days_left": days_left,
        "is_archived_branch": node.is_in_archived_branch,
        "can_edit": policy.can_edit_node(user, node),
        "can_change_owner": policy.can_change_owner(user, node),
        "can_start_submit": policy.can_start_or_submit_task(user, node),
        "is_self_managed": policy.is_self_managed_task(user, node),
        "can_review_unblock": policy.can_review_or_unblock_task(user, node),
        "can_comment": policy.can_comment_on_task(user, node),
        "can_accept": policy.can_accept_node(user, node),
        "total_children": total_children,
        "undone_children": undone_children,
        "can_archive": policy.can_archive_or_restore(user, node),
        "can_delete": policy.can_delete_node(user, node),
        "can_manage_files": policy.can_manage_assignment_files(user, node),
        "edit_owners": edit_owners,
        "edit_depts": edit_depts,
        "can_change_dept": can_change_dept,
        "editable_statuses": editable_statuses,
        "priorities": Priority.choices,
    }


@tag_login_required
@require_GET
def detail_modal_view(request, node_id: int):
    node = get_object_or_404(
        WorkNode.objects.select_related("parent", "project", "phase", "owner", "assigned_by", "department"),
        pk=node_id,
    )
    if not policy.can_view_node(request.user, node):
        return htmx_error_response("Bạn không có quyền xem mục công việc này.", status=403)

    tab = request.GET.get("tab", "comments")
    if tab not in ("comments", "history"):
        tab = "comments"
    edit_mode = request.GET.get("edit") == "1" and policy.can_edit_node(request.user, node)
    inline_action = request.GET.get("action", "")
    show_all_history = request.GET.get("history_all") == "1"

    ctx = _render_detail_context(
        request,
        node,
        tab=tab,
        edit_mode=edit_mode,
        inline_action=inline_action,
        show_all_history=show_all_history,
    )
    return render(request, "modals/_detail_modal.html", ctx)


@tag_login_required
@require_POST
def edit_node_submit_view(request, node_id: int):
    node = get_object_or_404(
        WorkNode.objects.select_related("parent", "project", "phase", "owner", "assigned_by", "department"),
        pk=node_id,
    )
    try:
        start_date = parse_iso_date(request.POST.get("start_date"))
        due_date = parse_iso_date(request.POST.get("due_date"))
    except ValueError:
        return htmx_error_response("Định dạng ngày không hợp lệ.")

    owner = None
    if request.POST.get("owner_id"):
        owner = User.objects.filter(pk=request.POST.get("owner_id")).first()

    department = None
    if request.POST.get("department_id"):
        department = Department.objects.filter(pk=request.POST.get("department_id")).first()

    progress = None
    if node.level == Level.TASK and request.POST.get("progress") not in (None, ""):
        try:
            progress = int(request.POST.get("progress"))
        except ValueError:
            return htmx_error_response("Tiến độ không hợp lệ.")

    try:
        services.update_node(
            request.user,
            node,
            title=request.POST.get("title"),
            code=request.POST.get("code"),
            description=request.POST.get("description"),
            owner=owner,
            department=department,
            start_date=start_date,
            due_date=due_date,
            priority=request.POST.get("priority") if node.level == Level.TASK else None,
            status=request.POST.get("status") or None,
            progress=progress,
            exec_note=request.POST.get("exec_note") if node.level == Level.PHASE else None,
            bottleneck_alert=request.POST.get("bottleneck_alert") if node.level == Level.PHASE else None,
            request=request,
        )
    except (services.DomainError, PermissionDenied) as exc:
        return htmx_error_response(first_error_message(exc), status=403 if isinstance(exc, PermissionDenied) else 400)

    node.refresh_from_db()
    ctx = _render_detail_context(request, node, edit_mode=False)
    resp = render(request, "modals/_detail_modal.html", ctx)
    return set_htmx_toast(resp, "success", f"Đã lưu thay đổi cho {node.code}.", extra_triggers={"tagRefresh": True})


@tag_login_required
@require_POST
def node_action_view(request, node_id: int, action: str):
    node = get_object_or_404(
        WorkNode.objects.select_related("parent", "project", "phase", "owner", "assigned_by", "department"),
        pk=node_id,
    )
    note = request.POST.get("note", "")
    uploaded_files = request.FILES.getlist("files")
    toast_type = "success"
    toast_msg = "Đã cập nhật thành công."

    try:
        if action == "start":
            services.start_task(request.user, node, note=note, request=request)
            toast_msg = f"{node.code} đã chuyển sang Đang làm."
        elif action == "submit":
            was_self = policy.is_self_managed_task(request.user, node)
            services.submit_or_complete_task(
                request.user, node, note=note, uploaded_files=uploaded_files, request=request
            )
            toast_msg = f"{node.code} đã hoàn thành (Đã xong)." if was_self else f"{node.code} đã gửi Chờ duyệt."
        elif action == "approve":
            services.approve_task(
                request.user, node, note=note, uploaded_files=uploaded_files, request=request
            )
            toast_msg = f"Đã duyệt hoàn thành {node.code}."
        elif action == "reject":
            services.reject_task(
                request.user, node, reason=note, uploaded_files=uploaded_files, request=request
            )
            toast_type = "warning"
            toast_msg = f"Đã trả {node.code} về Đang làm."
        elif action == "unblock":
            services.unblock_task(
                request.user, node, note=note, uploaded_files=uploaded_files, request=request
            )
            toast_msg = f"Đã gỡ vướng mắc cho {node.code}."
        elif action == "block":
            services.transition_task_by_assignee(
                request.user,
                node,
                new_status=Status.BLOCKED,
                note=note,
                uploaded_files=uploaded_files,
                request=request,
            )
            toast_type = "warning"
            toast_msg = f"Đã chuyển {node.code} sang trạng thái Đang vướng."
        elif action == "recall-block":
            services.transition_task_by_assignee(
                request.user, node, new_status=Status.NOT_STARTED, note=note, request=request
            )
            toast_msg = f"Đã thu hồi vướng mắc cho {node.code}."
        elif action == "comment":
            c_type = request.POST.get("comment_type", CommentType.NOTE)
            services.post_task_comment(
                request.user,
                node,
                comment_type=c_type,
                content=note,
                uploaded_files=uploaded_files,
                request=request,
            )
            if c_type == CommentType.BLOCKER:
                toast_type = "warning"
                toast_msg = "Đã gửi báo vướng mắc (không ép đổi trạng thái làm việc)."
            else:
                toast_msg = "Đã gửi ghi chú."
        elif action == "accept":
            services.accept_node(request.user, node, request=request)
            toast_msg = f"Đã nghiệm thu hoàn tất {node.get_level_display()} {node.code}."
        elif action == "archive":
            services.archive_node(request.user, node, request=request)
            toast_type = "warning"
            toast_msg = f"Đã chuyển {node.code} vào Lưu trữ."
        elif action == "restore":
            services.restore_node(request.user, node, request=request)
            toast_msg = f"Đã khôi phục {node.code} từ Lưu trữ."
        elif action == "delete":
            code = node.code
            services.delete_node_permanently(request.user, node, request=request)
            resp = HttpResponse("")
            return set_htmx_toast(
                resp,
                "warning",
                f"Đã xóa vĩnh viễn {code} (lịch sử đã được sao chụp).",
                extra_triggers={"tagCloseModal": "detailDialog", "tagRefresh": True},
            )
        else:
            return htmx_error_response("Thao tác không được hỗ trợ.")
    except (services.DomainError, PermissionDenied) as exc:
        return htmx_error_response(first_error_message(exc), status=403 if isinstance(exc, PermissionDenied) else 400)

    # Nếu bấm nhanh từ danh sách (không mở modal) thì trả phản hồi nhẹ để trang tự làm mới
    if request.POST.get("from_list") == "1":
        resp = HttpResponse("")
        return set_htmx_toast(resp, toast_type, toast_msg, extra_triggers={"tagRefresh": True})

    node.refresh_from_db()
    ctx = _render_detail_context(request, node, tab="comments")
    resp = render(request, "modals/_detail_modal.html", ctx)
    return set_htmx_toast(resp, toast_type, toast_msg, extra_triggers={"tagRefresh": True})
