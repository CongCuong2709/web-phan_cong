"""Lớp kiểm soát phân quyền tập trung duy nhất — phản chiếu 100% Ma trận Phần 3.3."""

from django.db.models import Q, QuerySet

from core.constants import Level, Role, Status
from core.models import Attachment, AuditLog, DailyLog, User, WeeklyReport, WorkNode


# ---------------------------------------------------------------------------
# 1. Phân quyền không gian làm việc & vai trò tổng quát
# ---------------------------------------------------------------------------

def can_see_team_tab(user: User) -> bool:
    return bool(user.is_authenticated and (user.role == Role.ADMIN or user.is_dept_head))


def can_see_my_tasks_tab(user: User) -> bool:
    return bool(
        user.is_authenticated
        and (user.role in (Role.ADMIN, Role.EMPLOYEE) or user.is_dept_head)
    )


def can_see_overview_report(user: User) -> bool:
    return bool(
        user.is_authenticated
        and (user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR) or user.is_dept_head)
    )


def can_write_weekly_report(user: User) -> bool:
    """
    Đặc tả 5.6.1 & Tình huống biên #6:
    Chỉ Nhân viên và Trưởng phòng cấp nhân viên viết Báo cáo tuần.
    HĐQT, Quản trị hệ thống và Điều hành (kể cả kiêm Trưởng phòng) KHÔNG viết.
    """
    return bool(user.is_authenticated and user.role == Role.EMPLOYEE)


def can_see_weekly_summary(user: User) -> bool:
    return can_see_overview_report(user)


def can_view_archived_toggle(user: User) -> bool:
    return bool(user.is_authenticated and user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR))


def can_view_all_audit_logs(user: User) -> bool:
    return bool(user.is_authenticated and user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR))


def can_view_directory(user: User) -> bool:
    return bool(
        user.is_authenticated
        and (user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR) or user.is_dept_head)
    )


def default_tab_for_user(user: User) -> str:
    """Tab mặc định đầu tiên theo Đặc tả 6.2 & 7.1."""
    if user.role in (Role.BOARD, Role.DIRECTOR) and not user.is_dept_head:
        return "reports"
    if user.role == Role.EMPLOYEE and not user.is_dept_head:
        return "my_tasks"
    return "tree"


def allowed_tabs_for_user(user: User) -> list[str]:
    if user.role in (Role.BOARD, Role.DIRECTOR) and not user.is_dept_head:
        return ["tree", "reports"]
    if user.role == Role.EMPLOYEE and not user.is_dept_head:
        return ["my_tasks", "tree", "reports"]
    return ["tree", "team", "my_tasks", "reports"]


# ---------------------------------------------------------------------------
# 2. Phạm vi đọc Cây công việc & Danh bạ (Chống IDOR / Leak)
# ---------------------------------------------------------------------------

def visible_nodes_queryset(user: User, include_archived: bool = False) -> QuerySet[WorkNode]:
    qs = WorkNode.objects.select_related(
        "parent", "project", "phase", "owner", "assigned_by", "department"
    )
    if not (include_archived and can_view_archived_toggle(user)):
        qs = qs.active()

    if user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR):
        return qs

    if user.is_dept_head:
        head_depts = user.head_department_ids
        return qs.filter(
            Q(level__in=[Level.PROJECT, Level.PHASE, Level.CATEGORY])
            | Q(
                level=Level.TASK,
                owner_id=user.id,
            )
            | Q(
                level=Level.TASK,
                parent__owner_id=user.id,
            )
            | Q(
                level=Level.TASK,
                department_id__in=head_depts,
            )
        )

    # Nhân viên thường: chỉ T4 của chính mình + chuỗi T1-T3 tổ tiên chỉ đọc
    my_tasks = list(
        qs.filter(level=Level.TASK, owner_id=user.id).values_list(
            "id", "parent_id", "phase_id", "project_id"
        )
    )
    allowed_ids: set[int] = set()
    for tid, cid, phid, prid in my_tasks:
        allowed_ids.add(tid)
        if cid:
            allowed_ids.add(cid)
        if phid:
            allowed_ids.add(phid)
        if prid:
            allowed_ids.add(prid)
    if not allowed_ids:
        return qs.none()
    return qs.filter(id__in=allowed_ids)


def can_view_node(user: User, node: WorkNode) -> bool:
    if not user.is_authenticated:
        return False
    if node.is_in_archived_branch and not can_view_archived_toggle(user):
        return False
    if user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR):
        return True
    if user.is_dept_head:
        if node.level in (Level.PROJECT, Level.PHASE, Level.CATEGORY):
            return True
        return (
            node.owner_id == user.id
            or (node.parent_id and node.parent and node.parent.owner_id == user.id)
            or (node.department_id in user.head_department_ids)
        )
    # Nhân viên thường
    if node.level == Level.TASK:
        return node.owner_id == user.id
    # T1-T3 chỉ xem được khi có ít nhất 1 T4 đang hoạt động của mình nằm bên dưới
    base = WorkNode.objects.active().filter(level=Level.TASK, owner_id=user.id)
    if node.level == Level.CATEGORY:
        return base.filter(parent_id=node.id).exists()
    if node.level == Level.PHASE:
        return base.filter(phase_id=node.id).exists()
    if node.level == Level.PROJECT:
        return base.filter(project_id=node.id).exists()
    return False


def visible_directory_users(user: User) -> QuerySet[User]:
    if not can_view_directory(user):
        return User.objects.none()
    qs = User.objects.filter(is_active=True).prefetch_related("user_departments__department")
    if user.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR):
        return qs
    return qs.filter(user_departments__department_id__in=user.head_department_ids).distinct()


# ---------------------------------------------------------------------------
# 3. Quyền Khởi tạo, Chỉnh sửa, Điều chuyển, Chuyển trạng thái, Nghiệm thu
# ---------------------------------------------------------------------------

def creatable_levels(user: User) -> list[int]:
    if not user.is_authenticated:
        return []
    if user.role == Role.ADMIN:
        return [Level.PROJECT, Level.PHASE, Level.CATEGORY, Level.TASK]
    levels: list[int] = []
    if user.role == Role.BOARD:
        # HĐQT tạo Dự án (T1), giao Hạng mục (T3) và giao Đầu việc trực tiếp (T4) cho đúng Trưởng phòng
        levels.extend([Level.PROJECT, Level.CATEGORY, Level.TASK])
    if user.role == Role.DIRECTOR:
        levels.extend([Level.PHASE, Level.CATEGORY])
    if user.is_dept_head and Level.TASK not in levels:
        levels.append(Level.TASK)
    return levels


def is_board_assigned_task(task: WorkNode) -> bool:
    """Đầu việc T4 do Hội đồng quản trị giao trực tiếp cho Trưởng phòng."""
    return bool(
        task.level == Level.TASK
        and task.assigned_by_id
        and task.assigned_by
        and task.assigned_by.role == Role.BOARD
    )


def can_create_node(user: User, level: int, parent: WorkNode | None = None) -> bool:
    if not user.is_authenticated:
        return False
    if level == Level.PROJECT:
        return parent is None and user.role in (Role.ADMIN, Role.BOARD)

    if parent is None or parent.level != level - 1 or parent.is_in_archived_branch:
        return False

    if user.role == Role.ADMIN:
        return True
    if level == Level.PHASE:
        return user.role == Role.DIRECTOR and parent.project_owner_id == user.id
    if level == Level.CATEGORY:
        if user.role == Role.BOARD:
            return True
        return user.role == Role.DIRECTOR and parent.project_owner_id == user.id
    if level == Level.TASK:
        if user.role == Role.BOARD:
            return parent.level == Level.CATEGORY
        return (
            parent.level == Level.CATEGORY
            and parent.owner_id == user.id
            and user.is_head_of(parent.department_id)
        )
    return False


def can_edit_node(user: User, node: WorkNode) -> bool:
    if not user.is_authenticated or node.is_in_archived_branch:
        return False
    if user.role == Role.ADMIN:
        return True
    if node.level == Level.PROJECT:
        return user.role == Role.BOARD or (user.role == Role.DIRECTOR and node.owner_id == user.id)
    if node.level == Level.PHASE:
        return user.role == Role.DIRECTOR and node.project_owner_id == user.id
    if node.level == Level.CATEGORY:
        return (user.role == Role.BOARD and node.created_by_id == user.id) or (
            user.role == Role.DIRECTOR and node.project_owner_id == user.id
        )
    if node.level == Level.TASK:
        if is_board_assigned_task(node):
            return user.role == Role.BOARD
        return bool(node.parent_id and node.parent and node.parent.owner_id == user.id)
    return False


def can_change_owner(user: User, node: WorkNode) -> bool:
    """Đặc tả 3.3 & 5.1: Điều hành không tự đổi người phụ trách Dự án; T2 không đổi độc lập."""
    if not user.is_authenticated or node.is_in_archived_branch:
        return False
    if node.level == Level.PHASE:
        return False
    if user.role == Role.ADMIN:
        return True
    if node.level == Level.PROJECT:
        return user.role == Role.BOARD
    if node.level == Level.CATEGORY:
        return (user.role == Role.BOARD and node.created_by_id == user.id) or (
            user.role == Role.DIRECTOR and node.project_owner_id == user.id
        )
    if node.level == Level.TASK:
        if is_board_assigned_task(node):
            return user.role == Role.BOARD
        return bool(node.parent_id and node.parent and node.parent.owner_id == user.id)
    return False


def is_self_managed_task(user: User, task: WorkNode) -> bool:
    """
    Trưởng phòng tự làm đầu việc do chính mình/nội bộ tạo trong hạng mục mình phụ trách.
    LƯU Ý: Nếu đầu việc do HĐQT giao cho Trưởng phòng -> KHÔNG tự hoàn thành, phải Báo xong để HĐQT duyệt!
    """
    if is_board_assigned_task(task):
        return False
    return bool(
        task.level == Level.TASK
        and task.owner_id == user.id
        and task.parent_id
        and task.parent
        and task.parent.owner_id == user.id
    )


def can_start_or_submit_task(user: User, task: WorkNode) -> bool:
    if not user.is_authenticated or task.level != Level.TASK or task.is_in_archived_branch:
        return False
    if task.status == Status.DONE:
        return False
    return user.role == Role.ADMIN or task.owner_id == user.id


def can_review_or_unblock_task(user: User, task: WorkNode) -> bool:
    if not user.is_authenticated or task.level != Level.TASK or task.is_in_archived_branch:
        return False
    if task.status == Status.DONE:
        return False
    if user.role == Role.ADMIN:
        return True
    if is_board_assigned_task(task):
        return user.role == Role.BOARD
    return bool(task.parent_id and task.parent and task.parent.owner_id == user.id)


def can_comment_on_task(user: User, task: WorkNode) -> bool:
    if not user.is_authenticated or task.level != Level.TASK or task.is_in_archived_branch:
        return False
    if task.status == Status.DONE:
        return False
    return can_view_node(user, task)


def can_accept_node(user: User, node: WorkNode) -> bool:
    """Nghiệm thu T1-T3 (Đặc tả 3.3 & 5.3)."""
    if not user.is_authenticated or node.level == Level.TASK or node.is_in_archived_branch:
        return False
    if node.status == Status.DONE:
        return False
    if user.role == Role.ADMIN:
        return True
    if node.level == Level.CATEGORY:
        return node.owner_id == user.id
    if node.level in (Level.PHASE, Level.PROJECT):
        return user.role == Role.DIRECTOR and node.project_owner_id == user.id
    return False


def can_archive_or_restore(user: User, node: WorkNode) -> bool:
    """Lưu trữ / Khôi phục chỉ áp dụng cho T1 & T2 (Đặc tả 3.3 & 5.5)."""
    if not user.is_authenticated or node.level not in (Level.PROJECT, Level.PHASE):
        return False
    if user.role == Role.ADMIN:
        return True
    if node.level == Level.PROJECT:
        return user.role == Role.BOARD or (user.role == Role.DIRECTOR and node.owner_id == user.id)
    if node.level == Level.PHASE:
        return user.role == Role.DIRECTOR and node.project_owner_id == user.id
    return False


def can_delete_node(user: User, node: WorkNode) -> bool:
    """Duy nhất Quản trị hệ thống được xóa vĩnh viễn (Đặc tả 3.3 & 5.5)."""
    return bool(user.is_authenticated and user.role == Role.ADMIN)


# ---------------------------------------------------------------------------
# 4. Tệp đính kèm, Nhật ký hằng ngày, Báo cáo tuần, Audit Log
# ---------------------------------------------------------------------------

def can_manage_assignment_files(user: User, node: WorkNode) -> bool:
    """Thêm/Xóa tệp khi tạo hoặc giao việc (Đặc tả 3.3 & 9.1)."""
    if not user.is_authenticated or node.is_in_archived_branch:
        return False
    if user.role == Role.ADMIN:
        return True
    if node.level == Level.PROJECT:
        return user.role == Role.BOARD or (user.role == Role.DIRECTOR and node.owner_id == user.id)
    if node.level == Level.PHASE:
        return user.role == Role.DIRECTOR and node.project_owner_id == user.id
    if node.level == Level.CATEGORY:
        return (user.role == Role.BOARD and node.created_by_id == user.id) or (
            user.role == Role.DIRECTOR and node.project_owner_id == user.id
        )
    if node.level == Level.TASK:
        if is_board_assigned_task(node):
            return user.role == Role.BOARD
        return bool(
            (node.parent_id and node.parent and node.parent.owner_id == user.id)
            or node.assigned_by_id == user.id
        )
    return False


def can_delete_attachment(user: User, attachment: Attachment) -> bool:
    """
    Đặc tả 9.1:
    - Tệp gắn trong tin nhắn Trao đổi: KHÔNG AI được xóa.
    - Tệp khi tạo/giao việc: chỉ người tải lên (có quyền đính kèm mục) hoặc Admin, và mục chưa Lưu trữ.
    """
    if not user.is_authenticated or attachment.is_comment_attachment:
        return False
    if attachment.node.is_in_archived_branch:
        return False
    if user.role == Role.ADMIN:
        return True
    return attachment.uploaded_by_id == user.id and can_manage_assignment_files(
        user, attachment.node
    )


def can_write_daily_log(user: User, task: WorkNode) -> bool:
    if not user.is_authenticated or task.level != Level.TASK or task.is_in_archived_branch:
        return False
    if task.status == Status.DONE:
        return False
    return (
        user.role == Role.ADMIN
        or task.owner_id == user.id
        or bool(task.parent_id and task.parent and task.parent.owner_id == user.id)
    )


def can_delete_daily_log(user: User, log: DailyLog) -> bool:
    if not user.is_authenticated or log.task.is_in_archived_branch:
        return False
    return user.role == Role.ADMIN or bool(
        log.task.parent_id and log.task.parent and log.task.parent.owner_id == user.id
    )


def weekly_report_target_users(viewer: User) -> QuerySet[User]:
    """Danh sách nhân sự thuộc diện viết Báo cáo tuần mà viewer có quyền xem tổng hợp."""
    eligible = User.objects.filter(is_active=True, role=Role.EMPLOYEE).prefetch_related(
        "user_departments__department"
    )
    if viewer.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR):
        return eligible
    if viewer.is_dept_head:
        return eligible.filter(
            user_departments__department_id__in=viewer.head_department_ids
        ).distinct()
    return eligible.filter(id=viewer.id)


def can_view_weekly_report(viewer: User, author: User) -> bool:
    if not viewer.is_authenticated:
        return False
    if viewer.id == author.id:
        return True
    if viewer.role in (Role.ADMIN, Role.BOARD, Role.DIRECTOR):
        return True
    if viewer.is_dept_head:
        return bool(author.department_ids & viewer.head_department_ids)
    return False


def can_view_node_audit_logs(user: User, node: WorkNode) -> bool:
    """Tình huống biên #10: Nhân viên không xem lịch sử việc người khác; Trưởng phòng chỉ xem phạm vi phòng mình."""
    if can_view_all_audit_logs(user):
        return True
    return can_view_node(user, node)


def visible_team_tasks_queryset(user: User) -> QuerySet[WorkNode]:
    """Các đầu việc T4 hiển thị trên màn hình Giao việc nhóm."""
    qs = WorkNode.objects.active().filter(level=Level.TASK).select_related(
        "parent", "project", "phase", "owner", "assigned_by", "department"
    )
    if user.role == Role.ADMIN:
        return qs
    if user.is_dept_head:
        return qs.filter(parent__owner_id=user.id)
    return qs.none()
