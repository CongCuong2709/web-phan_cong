"""Toàn bộ lõi nghiệp vụ giao dịch nguyên tử (Single Source of Invariants) cho TAG."""

import re
from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from core import files as file_service
from core import policy, rules
from core.constants import (
    ALLOWED_STATUS_TRANSITIONS,
    ASSIGNEE_ALLOWED_TRANSITIONS,
    CommentType,
    LEVEL_CODE_PREFIX,
    Level,
    NotificationKind,
    Priority,
    Role,
    Status,
    WeeklyStatus,
)
from core.dates import format_date_vn, format_short_date_vn, today_vn, week_bounds_vn
from core.models import (
    Attachment,
    AuditLog,
    DailyLog,
    Department,
    Notification,
    TaskComment,
    User,
    WeeklyReport,
    WeeklyReportItem,
    WorkNode,
)


class DomainError(ValidationError):
    """Lỗi nghiệp vụ rõ ràng bằng tiếng Việt để trả thẳng ra giao diện."""


def record_audit(
    *,
    entity_type: str,
    entity_id,
    action: str,
    summary: str,
    actor: User | None,
    before_data: dict | None = None,
    after_data: dict | None = None,
    request=None,
) -> AuditLog:
    return AuditLog.objects.create(
        entity_type=entity_type,
        entity_id=str(entity_id),
        action=action,
        summary=summary[:500],
        before_data=before_data,
        after_data=after_data,
        actor=actor if (actor and actor.pk) else None,
        actor_username=actor.username if actor else "system",
        ip_address=rules.get_client_ip(request),
        user_agent=rules.get_user_agent(request),
    )


def _task_reviewer(task: WorkNode) -> User | None:
    """Đầu mối duyệt / nhận báo vướng mắc của đầu việc T4 (HĐQT nếu HĐQT giao; ngược lại Trưởng phòng phụ trách Hạng mục)."""
    if policy.is_board_assigned_task(task):
        return task.assigned_by
    return task.parent.owner if task.parent_id else None


def _compute_notification_url(recipient: User, node: WorkNode, kind: str) -> str:
    """Chọn đúng màn hình phù hợp vai trò người nhận và tự mở hộp thoại Chi tiết đúng tab."""
    if node.level < Level.TASK:
        return f"/tree/?task={node.id}&tab=history"
    if recipient.id == node.owner_id and policy.can_see_my_tasks_tab(recipient):
        if kind == NotificationKind.APPROVED:
            return f"/my-tasks/?filter=done&task={node.id}&tab=comments"
        return f"/my-tasks/?task={node.id}&tab=comments"
    if policy.can_see_team_tab(recipient):
        return f"/team/?task={node.id}&tab=comments"
    return f"/tree/?task={node.id}&tab=comments"


def notify_user(
    *,
    recipient: User | None,
    actor: User | None,
    node: WorkNode,
    kind: str,
    title: str,
    excerpt: str = "",
) -> Notification | None:
    """Tạo thông báo nội bộ Cấp 1 (tuyệt đối không tự báo cho chính người thao tác)."""
    if not recipient or not recipient.pk or not recipient.is_active:
        return None
    if actor and actor.pk and recipient.id == actor.id:
        return None
    clean_excerpt = (excerpt or "").strip()
    if len(clean_excerpt) > 180:
        clean_excerpt = clean_excerpt[:177] + "..."
    return Notification.objects.create(
        recipient=recipient,
        actor=actor if (actor and actor.pk) else None,
        node=node,
        kind=kind,
        title=title[:255],
        excerpt=clean_excerpt,
        target_url=_compute_notification_url(recipient, node, kind),
    )


def _node_snapshot(node: WorkNode) -> dict:
    return {
        "id": node.id,
        "level": node.level,
        "code": node.code,
        "title": node.title,
        "owner_id": node.owner_id,
        "department_id": node.department_id,
        "start_date": node.start_date.isoformat() if node.start_date else None,
        "due_date": node.due_date.isoformat() if node.due_date else None,
        "status": node.status,
        "progress": node.progress,
        "priority": node.priority,
        "blocker_note": node.blocker_note,
        "archived_at": node.archived_at.isoformat() if node.archived_at else None,
    }


def suggest_next_code(level: int, parent: WorkNode | None = None) -> str:
    """Tự động gợi ý mã kế tiếp (DA-01, GD-01, HM-01, DV-01), cho phép người tạo sửa tay."""
    prefix = LEVEL_CODE_PREFIX[level]
    siblings = WorkNode.objects.filter(parent=parent).values_list("code", flat=True)
    existing = set(siblings)
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$", re.IGNORECASE)
    max_num = 0
    for code in existing:
        m = pattern.match((code or "").strip())
        if m:
            max_num = max(max_num, int(m.group(1)))
    candidate_num = max_num + 1
    while True:
        candidate = f"{prefix}-{candidate_num:02d}"
        if candidate not in existing:
            return candidate
        candidate_num += 1


def _validate_dates(
    *,
    parent: WorkNode | None,
    start_date: date | None,
    due_date: date | None,
    existing_node: WorkNode | None = None,
) -> None:
    """Kiểm tra thứ tự ngày và nguyên tắc lồng nhau 2 chiều Cha - Con (Đặc tả 5.2 & 11.3)."""
    if start_date and due_date and start_date > due_date:
        raise DomainError("Ngày bắt đầu không được đứng sau hạn chót.")

    if parent is not None:
        if parent.start_date:
            if start_date and start_date < parent.start_date:
                raise DomainError(
                    f"Ngày bắt đầu ({format_date_vn(start_date)}) sớm hơn ngày bắt đầu của mục cha "
                    f"{parent.code} ({format_date_vn(parent.start_date)})."
                )
            if due_date and due_date < parent.start_date:
                raise DomainError(
                    f"Hạn chót ({format_date_vn(due_date)}) sớm hơn ngày bắt đầu của mục cha "
                    f"{parent.code} ({format_date_vn(parent.start_date)})."
                )
        if parent.due_date:
            if due_date and due_date > parent.due_date:
                raise DomainError(
                    f"Hạn chót ({format_date_vn(due_date)}) vượt quá hạn chót của mục cha "
                    f"{parent.code} ({format_date_vn(parent.due_date)})."
                )
            if start_date and start_date > parent.due_date:
                raise DomainError(
                    f"Ngày bắt đầu ({format_date_vn(start_date)}) vượt quá hạn chót của mục cha "
                    f"{parent.code} ({format_date_vn(parent.due_date)})."
                )

    if existing_node is not None and existing_node.level < Level.TASK:
        children_qs = existing_node.children.all()
        if existing_node.level == Level.PROJECT:
            children_qs = children_qs.filter(archived_at__isnull=True)
        for child in children_qs:
            if start_date and child.start_date and child.start_date < start_date:
                raise DomainError(
                    f"Không thể dời ngày bắt đầu lên {format_date_vn(start_date)} vì mục con "
                    f"{child.code} bắt đầu từ {format_date_vn(child.start_date)}."
                )
            if start_date and child.due_date and child.due_date < start_date:
                raise DomainError(
                    f"Không thể dời ngày bắt đầu lên {format_date_vn(start_date)} vì mục con "
                    f"{child.code} có hạn chót {format_date_vn(child.due_date)}."
                )
            if due_date and child.due_date and child.due_date > due_date:
                raise DomainError(
                    f"Không thể thu hẹp hạn chót về {format_date_vn(due_date)} vì mục con "
                    f"{child.code} có hạn chót tới {format_date_vn(child.due_date)}."
                )
            if due_date and child.start_date and child.start_date > due_date:
                raise DomainError(
                    f"Không thể thu hẹp hạn chót về {format_date_vn(due_date)} vì mục con "
                    f"{child.code} bắt đầu từ {format_date_vn(child.start_date)}."
                )


def recalculate_ancestors(start_parent_id: int | None) -> None:
    """
    Tính lại tiến độ trung bình cộng làm tròn từ dưới lên (T4 -> T3 -> T2 -> T1)
    và tự động chuyển cha từ Chưa bắt đầu -> Đang làm khi có con triển khai.
    KHÔNG BAO GIỜ tự chuyển cha sang Chờ duyệt hay Đã xong (Đặc tả 5.3 & 5.4.1).
    """
    cur_id = start_parent_id
    while cur_id:
        parent = WorkNode.objects.filter(pk=cur_id).first()
        if not parent:
            break
        kids_qs = WorkNode.objects.filter(parent_id=parent.id)
        if parent.level == Level.PROJECT:
            kids_qs = kids_qs.filter(archived_at__isnull=True)
        kids = list(kids_qs.values("status", "progress"))

        if kids:
            new_progress = round(sum(k["progress"] for k in kids) / len(kids))
            any_started = any(
                k["status"] != Status.NOT_STARTED or k["progress"] > 0 for k in kids
            )
        else:
            new_progress = 0
            any_started = False

        update_fields = []
        if parent.progress != new_progress:
            parent.progress = new_progress
            update_fields.append("progress")
        if parent.status == Status.NOT_STARTED and any_started:
            parent.status = Status.IN_PROGRESS
            update_fields.append("status")

        if update_fields:
            parent.updated_at = timezone.now()
            update_fields.append("updated_at")
            parent.save(update_fields=update_fields)

        cur_id = parent.parent_id


def _attach_files_in_tx(
    *,
    node: WorkNode,
    user: User,
    uploaded_files,
    comment: TaskComment | None = None,
) -> list[Attachment]:
    created: list[Attachment] = []
    stored_keys: list[str] = []
    try:
        for uf in uploaded_files or []:
            if not uf:
                continue
            try:
                meta = file_service.validate_and_store_upload(uf)
            except ValidationError as exc:
                raise DomainError(exc.messages if hasattr(exc, "messages") else str(exc)) from exc
            stored_keys.append(meta["storage_key"])
            att = Attachment.objects.create(
                node=node,
                comment=comment,
                original_name=meta["original_name"],
                storage_key=meta["storage_key"],
                mime_type=meta["mime_type"],
                size_bytes=meta["size_bytes"],
                uploaded_by=user,
            )
            created.append(att)
    except Exception:
        for key in stored_keys:
            file_service.remove_stored_file(key)
        raise
    return created


# ---------------------------------------------------------------------------
# 1. Tạo, Sửa, Lưu trữ, Khôi phục, Xóa mục công việc (T1 - T4)
# ---------------------------------------------------------------------------

@transaction.atomic
def create_node(
    user: User,
    *,
    level: int,
    parent: WorkNode | None,
    code: str = "",
    title: str,
    description: str = "",
    owner: User | None = None,
    department: Department | None = None,
    start_date: date | None = None,
    due_date: date | None = None,
    priority: str = Priority.NORMAL,
    exec_note: str = "",
    bottleneck_alert: str = "",
    uploaded_files=None,
    request=None,
) -> WorkNode:
    if not policy.can_create_node(user, level, parent):
        raise PermissionDenied("Bạn không có quyền khởi tạo mục công việc ở tầng hoặc nhánh này.")

    title = (title or "").strip()
    if not title:
        raise DomainError("Tiêu đề công việc không được để trống.")

    code = (code or "").strip() or suggest_next_code(level, parent)
    if WorkNode.objects.filter(parent=parent, code__iexact=code).exists():
        raise DomainError(f"Mã '{code}' đã tồn tại trong cùng cấp cha. Vui lòng chọn mã khác.")

    _validate_dates(parent=parent, start_date=start_date, due_date=due_date)

    # Xác thực phân công theo đúng Luật 5.1
    project = None
    phase = None
    assigned_by = None

    if level == Level.PROJECT:
        if not owner or not owner.is_active or owner.role != Role.DIRECTOR:
            raise DomainError("Dự án bắt buộc phải chọn 1 thành viên Ban Điều hành đang hoạt động phụ trách.")
        department = None
    elif level == Level.PHASE:
        project = parent
        owner = parent.owner  # Luôn đi theo Điều hành của Dự án
        department = None
    elif level == Level.CATEGORY:
        project = parent.project
        phase = parent
        if not department:
            raise DomainError("Hạng mục bắt buộc phải gắn với một Phòng ban cụ thể.")
        if not owner or not owner.is_active or not owner.is_head_of(department.id):
            raise DomainError(
                f"Người phụ trách Hạng mục thuộc phòng {department.code} bắt buộc phải là "
                "Trưởng phòng đang hoạt động của phòng đó."
            )
    elif level == Level.TASK:
        project = parent.project
        phase = parent.phase
        department = parent.department
        if not owner or not owner.is_active:
            raise DomainError("Đầu việc bắt buộc phải chọn người thực hiện đang hoạt động.")
        if user.role == Role.BOARD:
            if not owner.is_head_of(department.id):
                raise DomainError(
                    f"Hội đồng quản trị chỉ được giao đầu việc trực tiếp cho Trưởng phòng của phòng {department.code}, "
                    "không giao vượt cấp xuống nhân viên."
                )
        elif owner.id != parent.owner_id and not owner.belongs_to(department.id):
            raise DomainError(
                f"Đầu việc chỉ được giao cho Trưởng phòng phụ trách Hạng mục hoặc nhân sự thuộc phòng {department.code}."
            )
        assigned_by = user
        if priority not in Priority.values:
            priority = Priority.NORMAL

    try:
        node = WorkNode.objects.create(
            level=level,
            parent=parent,
            project=project,
            phase=phase,
            code=code,
            title=title,
            description=(description or "").strip(),
            owner=owner,
            created_by=user,
            assigned_by=assigned_by,
            department=department,
            start_date=start_date,
            due_date=due_date,
            status=Status.NOT_STARTED,
            progress=0,
            priority=priority if level == Level.TASK else Priority.NORMAL,
            exec_note=(exec_note or "").strip() if level == Level.PHASE else "",
            bottleneck_alert=(bottleneck_alert or "").strip() if level == Level.PHASE else "",
        )
    except IntegrityError as exc:
        raise DomainError("Dữ liệu vi phạm ràng buộc hệ thống (trùng mã hoặc ngày không hợp lệ).") from exc

    if uploaded_files:
        _attach_files_in_tx(node=node, user=user, uploaded_files=uploaded_files)

    if parent:
        recalculate_ancestors(parent.id)

    record_audit(
        entity_type="work_node",
        entity_id=node.id,
        action="create",
        summary=f"Khởi tạo {node.get_level_display()} {node.code}: {node.title}",
        actor=user,
        after_data=_node_snapshot(node),
        request=request,
    )
    if level in (Level.PROJECT, Level.CATEGORY, Level.TASK):
        verb = "chỉ định bạn điều hành Dự án" if level == Level.PROJECT else f"giao cho bạn {node.get_level_display()}"
        due_hint = f"Hạn chót: {format_date_vn(node.due_date)}" if node.due_date else ""
        notify_user(
            recipient=node.owner,
            actor=user,
            node=node,
            kind=NotificationKind.ASSIGNED,
            title=f"{user.full_name} {verb} {node.code} · {node.title}",
            excerpt=due_hint,
        )
    return node


@transaction.atomic
def update_node(
    user: User,
    node: WorkNode,
    *,
    title: str | None = None,
    code: str | None = None,
    description: str | None = None,
    owner: User | None = None,
    department: Department | None = None,
    start_date: date | None = ...,
    due_date: date | None = ...,
    priority: str | None = None,
    status: str | None = None,
    progress: int | None = None,
    exec_note: str | None = None,
    bottleneck_alert: str | None = None,
    request=None,
) -> WorkNode:
    if not policy.can_edit_node(user, node):
        raise PermissionDenied("Bạn không có quyền chỉnh sửa mục công việc này.")

    before = _node_snapshot(node)
    old_owner_id = node.owner_id
    changed_progress = False

    if title is not None:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise DomainError("Tiêu đề không được để trống.")
        node.title = cleaned_title

    if code is not None:
        cleaned_code = code.strip()
        if not cleaned_code:
            raise DomainError("Mã hiển thị không được để trống.")
        if (
            cleaned_code.lower() != node.code.lower()
            and WorkNode.objects.filter(parent=node.parent, code__iexact=cleaned_code)
            .exclude(pk=node.pk)
            .exists()
        ):
            raise DomainError(f"Mã '{cleaned_code}' đã tồn tại trong cùng cấp cha.")
        node.code = cleaned_code

    if description is not None:
        node.description = description.strip()

    new_start = node.start_date if start_date is ... else start_date
    new_due = node.due_date if due_date is ... else due_date
    if new_start != node.start_date or new_due != node.due_date:
        _validate_dates(
            parent=node.parent,
            start_date=new_start,
            due_date=new_due,
            existing_node=node,
        )
        node.start_date = new_start
        node.due_date = new_due

    # Xử lý đổi phòng ban T3 (Quyết định #7: khóa nếu đã có T4 con)
    target_dept = node.department
    if node.level == Level.CATEGORY and department is not None and department.id != node.department_id:
        if node.children.exists():
            raise DomainError(
                "Không thể đổi Phòng ban của Hạng mục khi bên trong đã có Đầu việc. "
                "Chỉ được đổi sang Trưởng phòng khác cùng phòng ban hiện tại."
            )
        target_dept = department

    # Xử lý đổi người phụ trách theo đúng Luật 5.1 & 3.3
    if owner is not None and owner.id != node.owner_id:
        if not policy.can_change_owner(user, node):
            raise PermissionDenied("Bạn không có quyền thay đổi người phụ trách mục này.")
        if not owner.is_active:
            raise DomainError("Không thể giao cho tài khoản đã ngưng hoạt động.")
        if node.level == Level.PROJECT:
            if owner.role != Role.DIRECTOR:
                raise DomainError("Người phụ trách Dự án bắt buộc phải thuộc Ban Điều hành.")
            node.owner = owner
            # Đồng bộ toàn bộ Giai đoạn con theo Điều hành mới (Đặc tả 5.1.3)
            WorkNode.objects.filter(level=Level.PHASE, parent_id=node.id).update(
                owner=owner, updated_at=timezone.now()
            )
        elif node.level == Level.CATEGORY:
            if not target_dept or not owner.is_head_of(target_dept.id):
                raise DomainError(
                    f"Người phụ trách Hạng mục phải là Trưởng phòng của phòng {target_dept.code}."
                )
            node.owner = owner
            node.department = target_dept
        elif node.level == Level.TASK:
            if user.role == Role.BOARD:
                if not owner.is_head_of(node.department_id):
                    raise DomainError(
                        f"Hội đồng quản trị chỉ được giao đầu việc trực tiếp cho Trưởng phòng của phòng {node.department.code}."
                    )
            elif owner.id != node.parent.owner_id and not owner.belongs_to(node.department_id):
                raise DomainError(
                    f"Người thực hiện phải thuộc phòng {node.department.code} hoặc là Trưởng phòng phụ trách Hạng mục."
                )
            node.owner = owner
            node.assigned_by = user
    elif node.level == Level.CATEGORY and target_dept != node.department:
        if not node.owner.is_head_of(target_dept.id):
            raise DomainError(
                f"Người phụ trách hiện tại không phải Trưởng phòng của phòng {target_dept.code}."
            )
        node.department = target_dept

    if node.level == Level.TASK and priority is not None:
        if priority not in Priority.values:
            raise DomainError("Mức ưu tiên không hợp lệ.")
        node.priority = priority

    if node.level == Level.PHASE:
        if exec_note is not None:
            node.exec_note = exec_note.strip()
        if bottleneck_alert is not None:
            node.bottleneck_alert = bottleneck_alert.strip()

    # Luật chuyển trạng thái chặt (Đặc tả 5.3)
    if status is not None and status != node.status:
        if node.status == Status.DONE:
            raise DomainError("Công việc Đã xong là kết thúc vĩnh viễn, không thể đổi ngược trạng thái.")
        if node.level < Level.TASK and status == Status.DONE:
            raise DomainError("Không thể đổi tay mục cha sang Đã xong — phải thực hiện Nghiệm thu.")
        if status not in ALLOWED_STATUS_TRANSITIONS.get(node.status, set()):
            raise DomainError(
                f"Không thể chuyển trạng thái từ '{node.get_status_display()}' sang '{Status(status).label}'."
            )
        node.status = status
        changed_progress = True

    if node.level == Level.TASK and progress is not None:
        if progress < 0 or progress > 100:
            raise DomainError("Tiến độ phải nằm trong khoảng 0 đến 100%.")
        if progress != node.progress:
            node.progress = progress
            changed_progress = True

    node.save()

    if changed_progress and node.parent_id:
        recalculate_ancestors(node.parent_id)

    record_audit(
        entity_type="work_node",
        entity_id=node.id,
        action="update",
        summary=f"Cập nhật thông tin {node.get_level_display()} {node.code}",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(node),
        request=request,
    )
    if node.owner_id != old_owner_id and node.level in (Level.PROJECT, Level.CATEGORY, Level.TASK):
        due_hint = f"Hạn chót: {format_date_vn(node.due_date)}" if node.due_date else ""
        notify_user(
            recipient=node.owner,
            actor=user,
            node=node,
            kind=NotificationKind.ASSIGNED,
            title=f"{user.full_name} chuyển giao cho bạn {node.get_level_display()} {node.code} · {node.title}",
            excerpt=due_hint,
        )
    return node


# ---------------------------------------------------------------------------
# 2. Luồng thực thi, duyệt, trả về, gỡ vướng & trao đổi (T4)
# ---------------------------------------------------------------------------

@transaction.atomic
def start_task(user: User, task: WorkNode, note: str = "", request=None) -> WorkNode:
    if not policy.can_start_or_submit_task(user, task):
        raise PermissionDenied("Bạn không có quyền bắt đầu đầu việc này.")
    if task.status != Status.NOT_STARTED:
        raise DomainError("Chỉ có thể bấm Bắt đầu khi đầu việc đang ở trạng thái Chưa bắt đầu.")

    before = _node_snapshot(task)
    task.status = Status.IN_PROGRESS
    task.save(update_fields=["status", "updated_at"])

    clean_note = (note or "").strip()
    if clean_note:
        TaskComment.objects.create(
            task=task,
            comment_type=CommentType.START,
            content=clean_note,
            author=user,
        )
    recalculate_ancestors(task.parent_id)
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="status_change",
        summary=f"Bắt đầu thực hiện {task.code} (Chưa bắt đầu → Đang làm)",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(task),
        request=request,
    )
    return task


@transaction.atomic
def submit_or_complete_task(
    user: User,
    task: WorkNode,
    *,
    note: str = "",
    uploaded_files=None,
    request=None,
) -> WorkNode:
    """
    Nhân viên bấm Báo xong -> Chờ duyệt.
    Trưởng phòng tự làm đầu việc trong hạng mục mình phụ trách bấm Hoàn thành -> Đã xong trực tiếp (Đặc tả 5.1.2 & 11.8).
    """
    if not policy.can_start_or_submit_task(user, task):
        raise PermissionDenied("Bạn không có quyền báo xong đầu việc này.")
    if task.status != Status.IN_PROGRESS:
        raise DomainError("Chỉ có thể báo xong khi đầu việc đang ở trạng thái Đang làm.")

    before = _node_snapshot(task)
    self_complete = policy.is_self_managed_task(user, task)
    clean_note = (note or "").strip()
    has_files = bool(uploaded_files and any(uploaded_files))
    comment = None

    if self_complete:
        task.status = Status.DONE
        task.progress = 100
        task.blocker_note = ""
        task.save(update_fields=["status", "progress", "blocker_note", "updated_at"])
        TaskComment.objects.filter(
            task=task, comment_type=CommentType.BLOCKER, is_resolved=False
        ).update(is_resolved=True, resolved_by=user, resolved_at=timezone.now())
        if clean_note or has_files:
            comment = TaskComment.objects.create(
                task=task,
                comment_type=CommentType.COMPLETE,
                content=clean_note,
                author=user,
            )
        summary = f"Hoàn thành trực tiếp {task.code} (Đang làm → Đã xong)"
    else:
        task.status = Status.PENDING_REVIEW
        task.progress = 100
        task.save(update_fields=["status", "progress", "updated_at"])
        if clean_note or has_files:
            comment = TaskComment.objects.create(
                task=task,
                comment_type=CommentType.SUBMIT,
                content=clean_note,
                author=user,
            )
        summary = f"Báo xong {task.code} (Đang làm → Chờ duyệt)"

    if has_files and comment is not None:
        _attach_files_in_tx(node=task, comment=comment, user=user, uploaded_files=uploaded_files)

    recalculate_ancestors(task.parent_id)
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="status_change",
        summary=summary,
        actor=user,
        before_data=before,
        after_data=_node_snapshot(task),
        request=request,
    )
    if not self_complete:
        reviewer = _task_reviewer(task)
        if reviewer:
            notify_user(
                recipient=reviewer,
                actor=user,
                node=task,
                kind=NotificationKind.SUBMITTED,
                title=f"{user.full_name} đã báo xong {task.code} · {task.title} — chờ bạn duyệt",
                excerpt=clean_note,
            )
    return task


@transaction.atomic
def approve_task(
    user: User,
    task: WorkNode,
    *,
    note: str = "",
    uploaded_files=None,
    request=None,
) -> WorkNode:
    if not policy.can_review_or_unblock_task(user, task):
        raise PermissionDenied("Bạn không có quyền duyệt đầu việc này.")
    if task.status != Status.PENDING_REVIEW:
        raise DomainError("Chỉ có thể Duyệt khi đầu việc đang ở trạng thái Chờ duyệt.")

    before = _node_snapshot(task)
    task.status = Status.DONE
    task.progress = 100
    task.blocker_note = ""
    task.save(update_fields=["status", "progress", "blocker_note", "updated_at"])

    TaskComment.objects.filter(
        task=task, comment_type=CommentType.BLOCKER, is_resolved=False
    ).update(is_resolved=True, resolved_by=user, resolved_at=timezone.now())

    clean_note = (note or "").strip()
    has_files = bool(uploaded_files and any(uploaded_files))
    if clean_note or has_files:
        comment = TaskComment.objects.create(
            task=task,
            comment_type=CommentType.COMPLETE,
            content=clean_note,
            author=user,
        )
        if has_files:
            _attach_files_in_tx(node=task, comment=comment, user=user, uploaded_files=uploaded_files)

    recalculate_ancestors(task.parent_id)
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="approve",
        summary=f"Duyệt hoàn thành {task.code} (Chờ duyệt → Đã xong)",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(task),
        request=request,
    )
    notify_user(
        recipient=task.owner,
        actor=user,
        node=task,
        kind=NotificationKind.APPROVED,
        title=f"{user.full_name} đã duyệt hoàn thành {task.code} · {task.title}",
        excerpt=(note or "").strip(),
    )
    return task


@transaction.atomic
def reject_task(
    user: User,
    task: WorkNode,
    *,
    reason: str,
    uploaded_files=None,
    request=None,
) -> WorkNode:
    if not policy.can_review_or_unblock_task(user, task):
        raise PermissionDenied("Bạn không có quyền trả về đầu việc này.")
    if task.status != Status.PENDING_REVIEW:
        raise DomainError("Chỉ có thể Trả về khi đầu việc đang ở trạng thái Chờ duyệt.")
    reason = (reason or "").strip()
    if not reason:
        raise DomainError("Trả về làm lại bắt buộc phải nhập lý do cụ thể.")

    before = _node_snapshot(task)
    task.status = Status.IN_PROGRESS
    task.save(update_fields=["status", "updated_at"])

    comment = TaskComment.objects.create(
        task=task,
        comment_type=CommentType.REJECT,
        content=reason,
        author=user,
    )
    if uploaded_files:
        _attach_files_in_tx(node=task, comment=comment, user=user, uploaded_files=uploaded_files)

    recalculate_ancestors(task.parent_id)
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="reject",
        summary=f"Trả về làm lại {task.code}: {reason[:120]}",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(task),
        request=request,
    )
    notify_user(
        recipient=task.owner,
        actor=user,
        node=task,
        kind=NotificationKind.REJECTED,
        title=f"{user.full_name} trả về làm lại {task.code} · {task.title}",
        excerpt=reason,
    )
    return task


@transaction.atomic
def unblock_task(
    user: User,
    task: WorkNode,
    *,
    note: str = "",
    uploaded_files=None,
    request=None,
) -> WorkNode:
    if not policy.can_review_or_unblock_task(user, task):
        raise PermissionDenied("Bạn không có quyền gỡ vướng đầu việc này.")
    if not rules.needs_support(task):
        raise DomainError("Đầu việc này hiện không có vướng mắc cần gỡ.")

    before = _node_snapshot(task)
    task.blocker_note = ""
    if task.status == Status.BLOCKED:
        task.status = Status.IN_PROGRESS
    task.save(update_fields=["blocker_note", "status", "updated_at"])

    TaskComment.objects.filter(
        task=task, comment_type=CommentType.BLOCKER, is_resolved=False
    ).update(is_resolved=True, resolved_by=user, resolved_at=timezone.now())

    clean_note = (note or "").strip()
    has_files = bool(uploaded_files and any(uploaded_files))
    if clean_note or has_files:
        comment = TaskComment.objects.create(
            task=task,
            comment_type=CommentType.UNBLOCK,
            content=clean_note,
            author=user,
        )
        if has_files:
            _attach_files_in_tx(node=task, comment=comment, user=user, uploaded_files=uploaded_files)

    recalculate_ancestors(task.parent_id)
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="unblock",
        summary=f"Gỡ vướng mắc cho {task.code}",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(task),
        request=request,
    )
    notify_user(
        recipient=task.owner,
        actor=user,
        node=task,
        kind=NotificationKind.UNBLOCKED,
        title=f"{user.full_name} đã gỡ vướng mắc {task.code} · {task.title}",
        excerpt=(note or "").strip(),
    )
    return task


@transaction.atomic
def transition_task_by_assignee(
    user: User,
    task: WorkNode,
    *,
    new_status: str,
    note: str = "",
    uploaded_files=None,
    request=None,
) -> WorkNode:
    """Chuyển đổi trạng thái Đang làm -> Đang vướng hoặc Đang vướng -> Chưa bắt đầu cho người làm."""
    if not policy.can_start_or_submit_task(user, task):
        raise PermissionDenied("Bạn không có quyền chuyển trạng thái đầu việc này.")
    if (task.status, new_status) not in ASSIGNEE_ALLOWED_TRANSITIONS:
        raise DomainError("Chuyển đổi trạng thái không hợp lệ đối với người thực hiện.")

    before = _node_snapshot(task)
    note_clean = (note or "").strip()
    if new_status == Status.BLOCKED:
        if not note_clean:
            raise DomainError("Vui lòng mô tả nội dung vướng mắc.")
        task.status = Status.BLOCKED
        task.blocker_note = note_clean[:500]
        task.save(update_fields=["status", "blocker_note", "updated_at"])
        comment = TaskComment.objects.create(
            task=task,
            comment_type=CommentType.BLOCKER,
            content=note_clean,
            author=user,
        )
        if uploaded_files:
            _attach_files_in_tx(node=task, comment=comment, user=user, uploaded_files=uploaded_files)
    elif new_status == Status.NOT_STARTED:
        task.status = Status.NOT_STARTED
        task.blocker_note = ""
        task.save(update_fields=["status", "blocker_note", "updated_at"])
        TaskComment.objects.filter(
            task=task, comment_type=CommentType.BLOCKER, is_resolved=False
        ).update(is_resolved=True, resolved_by=user, resolved_at=timezone.now())
        if note_clean:
            TaskComment.objects.create(
                task=task,
                comment_type=CommentType.NOTE,
                content=note_clean,
                author=user,
            )
    else:
        raise DomainError("Vui lòng dùng nút thao tác chuyên biệt (Bắt đầu / Báo xong).")

    recalculate_ancestors(task.parent_id)
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="status_change",
        summary=f"Đổi trạng thái {task.code} sang {task.get_status_display()}",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(task),
        request=request,
    )
    if new_status == Status.BLOCKED:
        reviewer = _task_reviewer(task)
        if reviewer:
            notify_user(
                recipient=reviewer,
                actor=user,
                node=task,
                kind=NotificationKind.BLOCKER,
                title=f"{user.full_name} báo Đang vướng trên {task.code} · {task.title}",
                excerpt=note_clean,
            )
    return task


@transaction.atomic
def post_task_comment(
    user: User,
    task: WorkNode,
    *,
    comment_type: str,
    content: str,
    uploaded_files=None,
    request=None,
) -> TaskComment:
    """
    Gửi Ghi chú hoặc Báo vướng mắc nhanh (Đặc tả 5.4.1 & Tình huống biên #5).
    Báo vướng mắc gắn blocker_note lên đầu việc nhưng KHÔNG ép đổi trạng thái!
    """
    if not policy.can_comment_on_task(user, task):
        raise PermissionDenied("Bạn không có quyền trao đổi trên đầu việc này.")
    if comment_type not in (CommentType.NOTE, CommentType.BLOCKER):
        raise DomainError("Loại trao đổi không hợp lệ.")
    content = (content or "").strip()
    if not content and not uploaded_files:
        raise DomainError("Vui lòng nhập nội dung trao đổi hoặc chọn tệp đính kèm.")
    if comment_type == CommentType.BLOCKER and not content:
        raise DomainError("Vui lòng nhập rõ nội dung vướng mắc.")

    comment = TaskComment.objects.create(
        task=task,
        comment_type=comment_type,
        content=content,
        author=user,
    )
    if uploaded_files:
        _attach_files_in_tx(node=task, comment=comment, user=user, uploaded_files=uploaded_files)

    if comment_type == CommentType.BLOCKER:
        task.blocker_note = content[:500]
        task.save(update_fields=["blocker_note", "updated_at"])
        record_audit(
            entity_type="work_node",
            entity_id=task.id,
            action="blocker_reported",
            summary=f"Báo vướng mắc trên {task.code}: {content[:120]}",
            actor=user,
            after_data={"blocker_note": task.blocker_note},
            request=request,
        )
        reviewer = _task_reviewer(task)
        if reviewer:
            notify_user(
                recipient=reviewer,
                actor=user,
                node=task,
                kind=NotificationKind.BLOCKER,
                title=f"{user.full_name} báo vướng mắc {task.code} · {task.title}",
                excerpt=content,
            )
    else:
        record_audit(
            entity_type="work_node",
            entity_id=task.id,
            action="comment",
            summary=f"Gửi ghi chú trên {task.code}",
            actor=user,
            request=request,
        )
        # Báo đầu mối còn lại trên đầu việc (Người làm nhắn -> báo người duyệt; người duyệt nhắn -> báo người làm)
        reviewer = _task_reviewer(task)
        recipients = []
        if user.id == task.owner_id:
            if reviewer:
                recipients.append(reviewer)
        elif reviewer and user.id == reviewer.id:
            recipients.append(task.owner)
        else:
            recipients.append(task.owner)
            if reviewer and reviewer.id != task.owner_id:
                recipients.append(reviewer)
        for rec in recipients:
            notify_user(
                recipient=rec,
                actor=user,
                node=task,
                kind=NotificationKind.COMMENT,
                title=f"{user.full_name} nhắn trên {task.code} · {task.title}",
                excerpt=content or "(Đính kèm tệp)",
            )
    return comment


# ---------------------------------------------------------------------------
# 3. Nghiệm thu cha (T1-T3), Lưu trữ/Khôi phục (T1-T2), Xóa vĩnh viễn (Admin)
# ---------------------------------------------------------------------------

def count_undone_active_children(node: WorkNode) -> tuple[int, int]:
    """Trả về (tổng con trực tiếp đang hoạt động, số con chưa Đã xong)."""
    qs = node.children.all()
    if node.level == Level.PROJECT:
        qs = qs.filter(archived_at__isnull=True)
    total = qs.count()
    undone = qs.exclude(status=Status.DONE).count()
    return total, undone


@transaction.atomic
def accept_node(user: User, node: WorkNode, request=None) -> WorkNode:
    """Nghiệm thu T1-T3: bắt buộc 100% mục con trực tiếp đang hoạt động đã Đã xong (Đặc tả 5.3 & 11.4)."""
    if not policy.can_accept_node(user, node):
        raise PermissionDenied("Bạn không có quyền nghiệm thu mục này.")

    total, undone = count_undone_active_children(node)
    if total == 0:
        raise DomainError("Chưa thể nghiệm thu vì mục này chưa có mục con đang hoạt động nào bên trong.")
    if undone > 0:
        raise DomainError(f"Chưa thể nghiệm thu: vẫn còn {undone} mục con trực tiếp chưa hoàn tất.")

    before = _node_snapshot(node)
    node.status = Status.DONE
    node.progress = 100
    node.save(update_fields=["status", "progress", "updated_at"])

    if node.parent_id:
        recalculate_ancestors(node.parent_id)

    record_audit(
        entity_type="work_node",
        entity_id=node.id,
        action="accept",
        summary=f"Nghiệm thu hoàn tất {node.get_level_display()} {node.code}",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(node),
        request=request,
    )
    return node


@transaction.atomic
def archive_node(user: User, node: WorkNode, request=None) -> WorkNode:
    if not policy.can_archive_or_restore(user, node):
        raise PermissionDenied("Bạn không có quyền lưu trữ mục này.")
    if node.is_archived:
        return node

    before = _node_snapshot(node)
    node.archived_at = timezone.now()
    node.save(update_fields=["archived_at", "updated_at"])

    if node.parent_id:
        recalculate_ancestors(node.parent_id)

    record_audit(
        entity_type="work_node",
        entity_id=node.id,
        action="archive",
        summary=f"Lưu trữ {node.get_level_display()} {node.code}",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(node),
        request=request,
    )
    return node


@transaction.atomic
def restore_node(user: User, node: WorkNode, request=None) -> WorkNode:
    if not policy.can_archive_or_restore(user, node):
        raise PermissionDenied("Bạn không có quyền khôi phục mục này.")
    if not node.is_archived:
        return node
    if node.level == Level.PHASE and node.parent and node.parent.is_archived:
        raise DomainError("Dự án cha đang được Lưu trữ. Vui lòng khôi phục Dự án trước.")

    before = _node_snapshot(node)
    node.archived_at = None
    node.save(update_fields=["archived_at", "updated_at"])

    if node.parent_id:
        recalculate_ancestors(node.parent_id)

    record_audit(
        entity_type="work_node",
        entity_id=node.id,
        action="restore",
        summary=f"Khôi phục {node.get_level_display()} {node.code} từ Lưu trữ",
        actor=user,
        before_data=before,
        after_data=_node_snapshot(node),
        request=request,
    )
    return node


@transaction.atomic
def delete_node_permanently(user: User, node: WorkNode, request=None) -> None:
    """
    Chỉ Quản trị hệ thống. Chụp toàn bộ nhật ký & trao đổi của T4 vào AuditLog trước khi xóa,
    và chỉ xóa tệp vật lý sau khi DB commit thành công (Đặc tả 5.5 & 5.7.2).
    """
    if not policy.can_delete_node(user, node):
        raise PermissionDenied("Chỉ Quản trị hệ thống mới có quyền xóa vĩnh viễn dữ liệu.")

    parent_id = node.parent_id
    subtree_ids = [node.id]
    if node.level == Level.PROJECT:
        subtree_ids += list(WorkNode.objects.filter(project_id=node.id).values_list("id", flat=True))
    elif node.level == Level.PHASE:
        subtree_ids += list(WorkNode.objects.filter(phase_id=node.id).values_list("id", flat=True))
    elif node.level == Level.CATEGORY:
        subtree_ids += list(WorkNode.objects.filter(parent_id=node.id).values_list("id", flat=True))

    subtree_ids = list(set(subtree_ids))
    storage_keys = list(
        Attachment.objects.filter(node_id__in=subtree_ids).values_list("storage_key", flat=True)
    )

    # Chụp hồ sơ Nhật ký & Trao đổi của mọi T4 bị xóa (Đặc tả 5.7.2)
    task_ids = list(
        WorkNode.objects.filter(id__in=subtree_ids, level=Level.TASK).values_list("id", flat=True)
    )
    logs_snapshot = [
        {
            "task_id": dl.task_id,
            "log_date": dl.log_date.isoformat(),
            "work_done": dl.work_done,
            "result": dl.result,
            "issues": dl.issues,
            "progress": dl.progress,
            "author": dl.author.username if dl.author else "",
        }
        for dl in DailyLog.objects.filter(task_id__in=task_ids).select_related("author")
    ]
    comments_snapshot = [
        {
            "task_id": c.task_id,
            "type": c.comment_type,
            "content": c.content,
            "author": c.author.username if c.author else "",
            "created_at": c.created_at.isoformat(),
        }
        for c in TaskComment.objects.filter(task_id__in=task_ids).select_related("author")
    ]

    before_payload = {
        "node": _node_snapshot(node),
        "deleted_count": len(subtree_ids),
        "daily_logs": logs_snapshot,
        "comments": comments_snapshot,
    }
    node_id = node.id
    node_label = f"{node.get_level_display()} {node.code}"

    node.delete()

    if parent_id:
        recalculate_ancestors(parent_id)

    record_audit(
        entity_type="work_node",
        entity_id=node_id,
        action="delete",
        summary=f"Xóa vĩnh viễn {node_label} (đã sao chụp {len(logs_snapshot)} nhật ký & {len(comments_snapshot)} trao đổi)",
        actor=user,
        before_data=before_payload,
        request=request,
    )

    if storage_keys:
        transaction.on_commit(
            lambda keys=storage_keys: [file_service.remove_stored_file(k) for k in keys]
        )


# ---------------------------------------------------------------------------
# 4. Tệp giao việc, Nhật ký hằng ngày & Báo cáo tuần
# ---------------------------------------------------------------------------

@transaction.atomic
def add_assignment_attachments(user: User, node: WorkNode, uploaded_files, request=None) -> list[Attachment]:
    if not policy.can_manage_assignment_files(user, node):
        raise PermissionDenied("Bạn không có quyền đính kèm tệp giao việc cho mục này.")
    atts = _attach_files_in_tx(node=node, user=user, uploaded_files=uploaded_files)
    if atts:
        record_audit(
            entity_type="work_node",
            entity_id=node.id,
            action="attachment_add",
            summary=f"Đính kèm {len(atts)} tệp cho {node.code}",
            actor=user,
            after_data={"files": [a.original_name for a in atts]},
            request=request,
        )
    return atts


@transaction.atomic
def delete_attachment(user: User, attachment: Attachment, request=None) -> None:
    if not policy.can_delete_attachment(user, attachment):
        raise PermissionDenied("Không thể xóa tệp này (tệp trong trao đổi bất biến hoặc không đủ quyền).")
    storage_key = attachment.storage_key
    name = attachment.original_name
    node_id = attachment.node_id
    node_code = attachment.node.code

    attachment.delete()
    record_audit(
        entity_type="work_node",
        entity_id=node_id,
        action="attachment_delete",
        summary=f"Xóa tệp giao việc '{name}' khỏi {node_code}",
        actor=user,
        before_data={"original_name": name},
        request=request,
    )
    transaction.on_commit(lambda key=storage_key: file_service.remove_stored_file(key))


@transaction.atomic
def upsert_daily_log(
    user: User,
    task: WorkNode,
    *,
    work_done: str,
    result: str = "",
    issues: str = "",
    progress: int,
    log_date: date | None = None,
    request=None,
) -> DailyLog:
    """
    Mỗi đầu việc tối đa 1 bản ghi nhật ký/ngày (theo giờ VN).
    Ghi đè an toàn trong transaction BEGIN IMMEDIATE và tính lại tiến độ 4 tầng tức thì.
    """
    if not policy.can_write_daily_log(user, task):
        raise PermissionDenied("Bạn không có quyền ghi nhật ký cho đầu việc này.")
    work_done = (work_done or "").strip()
    if not work_done:
        raise DomainError("Vui lòng nhập nội dung công việc đã làm hôm nay.")
    if progress < 0 or progress > 100:
        raise DomainError("Tiến độ phải nằm trong khoảng 0 đến 100%.")

    target_date = log_date or today_vn()
    log, created = DailyLog.objects.update_or_create(
        task=task,
        log_date=target_date,
        defaults={
            "work_done": work_done,
            "result": (result or "").strip(),
            "issues": (issues or "").strip(),
            "progress": progress,
            "author": user,
        },
    )

    # Đồng bộ tiến độ đầu việc và cộng dồn lên T3 -> T2 -> T1
    update_fields = []
    if task.progress != progress:
        task.progress = progress
        update_fields.append("progress")
    if task.status == Status.NOT_STARTED and progress > 0:
        task.status = Status.IN_PROGRESS
        update_fields.append("status")
    if update_fields:
        task.updated_at = timezone.now()
        update_fields.append("updated_at")
        task.save(update_fields=update_fields)
        recalculate_ancestors(task.parent_id)

    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="daily_log",
        summary=f"{'Ghi' if created else 'Cập nhật'} nhật ký ngày {format_date_vn(target_date)} ({progress}%) cho {task.code}",
        actor=user,
        after_data={"log_date": target_date.isoformat(), "progress": progress},
        request=request,
    )
    return log


@transaction.atomic
def delete_daily_log(user: User, log: DailyLog, request=None) -> None:
    if not policy.can_delete_daily_log(user, log):
        raise PermissionDenied("Bạn không có quyền xóa nhật ký này.")
    task = log.task
    before = {"log_date": log.log_date.isoformat(), "work_done": log.work_done, "progress": log.progress}
    log.delete()
    record_audit(
        entity_type="work_node",
        entity_id=task.id,
        action="daily_log_delete",
        summary=f"Xóa nhật ký ngày {format_date_vn(date.fromisoformat(before['log_date']))} của {task.code}",
        actor=user,
        before_data=before,
        request=request,
    )


@transaction.atomic
def save_weekly_report(
    user: User,
    *,
    week_start: date,
    items_data: list[dict],
    request=None,
) -> WeeklyReport | None:
    """
    Chỉ Nhân viên & Trưởng phòng cấp nhân viên viết cho tuần hiện tại (T2-CN).
    Tuần không có nội dung không tạo bản ghi trống trong lịch sử (Đặc tả 5.6).
    """
    if not policy.can_write_weekly_report(user):
        raise PermissionDenied("Vai trò của bạn không thuộc diện lập Báo cáo tuần.")

    current_monday, current_sunday = week_bounds_vn()
    monday, sunday = week_bounds_vn(week_start)

    if monday > current_monday:
        raise DomainError("Không được tạo báo cáo trước cho các tuần tương lai.")
    if monday < current_monday:
        raise DomainError("Báo cáo tuần quá khứ đã khóa sổ ở chế độ chỉ đọc.")

    cleaned_items = []
    for raw in items_data or []:
        task_name = (raw.get("task_name") or "").strip()
        result = (raw.get("result") or "").strip()
        issues = (raw.get("issues") or "").strip()
        status_val = (raw.get("status") or WeeklyStatus.NOT_STARTED).strip()
        if status_val not in WeeklyStatus.values:
            status_val = WeeklyStatus.NOT_STARTED
        # Bỏ qua dòng hoàn toàn trống
        if not task_name and not result and not issues:
            continue
        if len(task_name) > 200:
            raise DomainError("Tên công việc trong báo cáo tuần tối đa 200 ký tự.")
        if len(result) > 500:
            raise DomainError("Kết quả đạt được tối đa 500 ký tự.")
        if len(issues) > 500:
            raise DomainError("Nội dung vướng mắc / đề xuất tối đa 500 ký tự.")
        cleaned_items.append(
            {
                "task_name": task_name or "(Chưa đặt tên)",
                "result": result,
                "status": status_val,
                "issues": issues,
            }
        )

    existing = WeeklyReport.objects.filter(user=user, week_start=monday).first()
    if not cleaned_items:
        if existing:
            existing.delete()
        return None

    report, _ = WeeklyReport.objects.update_or_create(
        user=user,
        week_start=monday,
        defaults={"week_end": sunday},
    )
    report.items.all().delete()
    WeeklyReportItem.objects.bulk_create(
        [
            WeeklyReportItem(
                report=report,
                sort_order=idx,
                task_name=item["task_name"],
                result=item["result"],
                status=item["status"],
                issues=item["issues"],
            )
            for idx, item in enumerate(cleaned_items, start=1)
        ]
    )
    report.save(update_fields=["updated_at"])

    record_audit(
        entity_type="weekly_report",
        entity_id=report.id,
        action="weekly_save",
        summary=f"Lưu báo cáo tuần {format_date_vn(monday)}–{format_date_vn(sunday)} ({len(cleaned_items)} dòng)",
        actor=user,
        after_data={"week_start": monday.isoformat(), "item_count": len(cleaned_items)},
        request=request,
    )
    return report
