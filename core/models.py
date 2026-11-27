import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import CheckConstraint, F, Q, UniqueConstraint
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.crypto import salted_hmac

from core.constants import (
    CommentType,
    Level,
    NotificationKind,
    Priority,
    Role,
    Status,
    WeeklyStatus,
)


def compute_initials(full_name: str, fallback: str = "U") -> str:
    parts = [p for p in (full_name or "").strip().split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    if len(parts) == 1:
        return parts[0][:2].upper()
    return fallback[:2].upper()


class Department(models.Model):
    code = models.CharField("Mã phòng ban", max_length=20, unique=True)
    name = models.CharField("Tên phòng ban", max_length=120)
    sort_order = models.PositiveSmallIntegerField("Thứ tự hiển thị", default=10)

    class Meta:
        ordering = ["sort_order", "code"]
        verbose_name = "Phòng ban"
        verbose_name_plural = "Phòng ban"

    def __str__(self) -> str:
        return f"{self.code} — {self.name}"


class UserManager(BaseUserManager):
    def create_user(self, username: str, password: str | None = None, **extra_fields):
        username = (username or "").strip()
        if not username:
            raise ValueError("Tên đăng nhập không được để trống.")
        user = self.model(username=username, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, username: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("role", Role.ADMIN)
        extra_fields.setdefault("full_name", "Quản trị hệ thống")
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(username, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    username = models.CharField("Tên đăng nhập", max_length=60, unique=True)
    full_name = models.CharField("Họ và tên", max_length=150)
    email = models.EmailField("Thư điện tử", blank=True, default="")
    role = models.CharField(
        "Cấp bậc",
        max_length=20,
        choices=Role.choices,
        default=Role.EMPLOYEE,
    )
    job_title = models.CharField("Chức danh hiển thị", max_length=120, blank=True, default="")
    initials = models.CharField("Chữ viết tắt", max_length=4, blank=True, default="")
    avatar_url = models.CharField("Ảnh đại diện", max_length=300, blank=True, default="")
    is_active = models.BooleanField("Đang hoạt động", default=True)
    is_staff = models.BooleanField("Quyền vào trang Admin", default=False)
    session_token = models.CharField(max_length=64, default="", editable=False)
    created_at = models.DateTimeField("Thời điểm tạo", auto_now_add=True)
    updated_at = models.DateTimeField("Cập nhật gần nhất", auto_now=True)

    departments = models.ManyToManyField(
        Department,
        through="UserDepartment",
        related_name="members",
        blank=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["full_name", "username"]
        verbose_name = "Tài khoản nhân sự"
        verbose_name_plural = "Tài khoản nhân sự"
        constraints = [
            UniqueConstraint(Lower("username"), name="uq_user_username_ci"),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} (@{self.username})"

    def save(self, *args, **kwargs):
        self.username = (self.username or "").strip()
        if not self.initials:
            self.initials = compute_initials(self.full_name, self.username)
        if not self.session_token:
            self.session_token = uuid.uuid4().hex
        if self.role == Role.ADMIN:
            self.is_staff = True
        # Nếu tài khoản vừa bị chuyển sang ngưng hoạt động, xoay session_token để thu hồi phiên ngay
        if self.pk and not self.is_active:
            old_active = (
                User.objects.filter(pk=self.pk).values_list("is_active", flat=True).first()
            )
            if old_active:
                self.session_token = uuid.uuid4().hex
        super().save(*args, **kwargs)

    def get_session_auth_hash(self) -> str:
        """
        Ghi đè để đổi mật khẩu KHÔNG ép đăng xuất phiên trên thiết bị khác (Đặc tả 6.3).
        Chỉ khi Admin vô hiệu hóa tài khoản hoặc xoay session_token mới thu hồi phiên.
        """
        return salted_hmac(
            "tag.auth.session_token",
            self.session_token or str(self.pk),
            algorithm="sha256",
        ).hexdigest()

    def _memberships(self):
        cache = getattr(self, "_cached_memberships", None)
        if cache is None:
            cache = list(
                self.user_departments.select_related("department").order_by(
                    "department__sort_order", "department__code"
                )
            )
            self._cached_memberships = cache
        return cache

    def clear_membership_cache(self):
        if hasattr(self, "_cached_memberships"):
            delattr(self, "_cached_memberships")

    @property
    def department_ids(self) -> set[int]:
        return {m.department_id for m in self._memberships()}

    @property
    def head_department_ids(self) -> set[int]:
        return {m.department_id for m in self._memberships() if m.is_head}

    @property
    def head_department_codes(self) -> list[str]:
        return [m.department.code for m in self._memberships() if m.is_head]

    @property
    def department_codes(self) -> list[str]:
        return [m.department.code for m in self._memberships()]

    @property
    def is_dept_head(self) -> bool:
        return bool(self.head_department_ids)

    def is_head_of(self, department_id: int | None) -> bool:
        return bool(department_id and department_id in self.head_department_ids)

    def belongs_to(self, department_id: int | None) -> bool:
        return bool(department_id and department_id in self.department_ids)

    @property
    def role_display_label(self) -> str:
        """Quy tắc hiển thị nhãn vai trò chuẩn (Đặc tả 3.2)."""
        head_codes = self.head_department_codes
        if not head_codes:
            return self.get_role_display()
        codes_str = ", ".join(head_codes)
        if self.role == Role.EMPLOYEE:
            return f"Trưởng phòng {codes_str}"
        return f"{self.get_role_display()} · Trưởng phòng {codes_str}"


class UserDepartment(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="user_departments",
        verbose_name="Nhân sự",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="user_departments",
        verbose_name="Phòng ban",
    )
    is_head = models.BooleanField("Là Trưởng phòng", default=False)

    class Meta:
        verbose_name = "Phân bổ phòng ban"
        verbose_name_plural = "Phân bổ phòng ban"
        constraints = [
            UniqueConstraint(fields=["user", "department"], name="uq_user_department"),
        ]

    def __str__(self) -> str:
        suffix = " (Trưởng phòng)" if self.is_head else ""
        return f"{self.user.username} → {self.department.code}{suffix}"


class WorkNodeQuerySet(models.QuerySet):
    def active(self):
        """Chỉ lấy các mục KHÔNG nằm trong nhánh đã Lưu trữ (chống leak dữ liệu lưu trữ)."""
        return self.filter(
            archived_at__isnull=True,
        ).filter(
            Q(project__isnull=True) | Q(project__archived_at__isnull=True),
        ).filter(
            Q(phase__isnull=True) | Q(phase__archived_at__isnull=True),
        )


class WorkNode(models.Model):
    level = models.PositiveSmallIntegerField("Tầng", choices=Level.choices)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Mục cha trực tiếp",
    )
    # Con trỏ truy vấn O(1) lên T1 (Dự án) và T2 (Giai đoạn) để lọc nhánh Lưu trữ & quyền nhanh
    project = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="project_descendants",
        verbose_name="Dự án gốc (T1)",
    )
    phase = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="phase_descendants",
        verbose_name="Giai đoạn gốc (T2)",
    )
    code = models.CharField("Mã hiển thị", max_length=40)
    title = models.CharField("Tiêu đề", max_length=255)
    description = models.TextField("Mô tả / Chỉ thị", blank=True, default="")
    owner = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="owned_nodes",
        verbose_name="Người phụ trách",
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_nodes",
        verbose_name="Người tạo",
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_nodes",
        verbose_name="Người giao việc",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="work_nodes",
        verbose_name="Phòng ban",
    )
    start_date = models.DateField("Ngày bắt đầu", null=True, blank=True)
    due_date = models.DateField("Hạn chót", null=True, blank=True)
    status = models.CharField(
        "Trạng thái",
        max_length=20,
        choices=Status.choices,
        default=Status.NOT_STARTED,
    )
    progress = models.PositiveSmallIntegerField("Tiến độ (%)", default=0)
    priority = models.CharField(
        "Mức ưu tiên",
        max_length=20,
        choices=Priority.choices,
        default=Priority.NORMAL,
    )
    # T2: Ghi chú điều hành & Cảnh báo điểm nghẽn
    exec_note = models.TextField("Ghi chú điều hành", blank=True, default="")
    bottleneck_alert = models.CharField("Cảnh báo điểm nghẽn", max_length=300, blank=True, default="")
    # T4: 1 dòng tóm tắt vướng mắc đang mở gần nhất
    blocker_note = models.CharField("Ghi chú vướng mắc hiện tại", max_length=500, blank=True, default="")
    # T1 & T2: Thời điểm lưu trữ
    archived_at = models.DateTimeField("Thời điểm lưu trữ", null=True, blank=True)
    created_at = models.DateTimeField("Thời điểm tạo", auto_now_add=True)
    updated_at = models.DateTimeField("Cập nhật gần nhất", auto_now=True)

    objects = WorkNodeQuerySet.as_manager()

    class Meta:
        ordering = ["level", "code", "id"]
        verbose_name = "Mục công việc"
        verbose_name_plural = "Cây công việc 4 tầng"
        constraints = [
            CheckConstraint(condition=Q(level__in=[1, 2, 3, 4]), name="ck_node_level_1_4"),
            CheckConstraint(condition=Q(progress__gte=0, progress__lte=100), name="ck_node_progress_0_100"),
            CheckConstraint(
                condition=Q(start_date__isnull=True)
                | Q(due_date__isnull=True)
                | Q(start_date__lte=F("due_date")),
                name="ck_node_start_lte_due",
            ),
            CheckConstraint(
                condition=(Q(level=1, parent__isnull=True) | Q(level__gt=1, parent__isnull=False)),
                name="ck_node_parent_level_consistency",
            ),
            UniqueConstraint(
                fields=["parent", "code"],
                condition=Q(parent__isnull=False),
                name="uq_node_parent_code",
            ),
            UniqueConstraint(
                fields=["code"],
                condition=Q(parent__isnull=True),
                name="uq_node_root_code",
            ),
        ]
        indexes = [
            models.Index(fields=["level", "status"]),
            models.Index(fields=["parent", "code"]),
            models.Index(fields=["owner", "level"]),
            models.Index(fields=["department", "level"]),
            models.Index(fields=["project", "archived_at"]),
            models.Index(fields=["phase", "archived_at"]),
        ]

    def __str__(self) -> str:
        return f"[T{self.level}] {self.code} — {self.title}"

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None

    @property
    def is_in_archived_branch(self) -> bool:
        if self.archived_at is not None:
            return True
        if self.project_id and self.project and self.project.archived_at is not None:
            return True
        if self.phase_id and self.phase and self.phase.archived_at is not None:
            return True
        return False

    @property
    def root_project(self) -> "WorkNode":
        return self if self.level == Level.PROJECT else self.project

    @property
    def project_owner_id(self) -> int:
        if self.level == Level.PROJECT:
            return self.owner_id
        if self.project_id and self.project:
            return self.project.owner_id
        return self.owner_id


class DailyLog(models.Model):
    task = models.ForeignKey(
        WorkNode,
        on_delete=models.CASCADE,
        related_name="daily_logs",
        verbose_name="Đầu việc",
    )
    log_date = models.DateField("Ngày nhật ký")
    work_done = models.TextField("Công việc đã làm")
    result = models.TextField("Kết quả đạt được", blank=True, default="")
    issues = models.TextField("Khó khăn / Vướng mắc", blank=True, default="")
    progress = models.PositiveSmallIntegerField("Tiến độ (%)", default=0)
    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="daily_logs",
        verbose_name="Người ghi",
    )
    created_at = models.DateTimeField("Thời điểm ghi", auto_now_add=True)
    updated_at = models.DateTimeField("Cập nhật gần nhất", auto_now=True)

    class Meta:
        ordering = ["-log_date", "-updated_at"]
        verbose_name = "Nhật ký hằng ngày"
        verbose_name_plural = "Nhật ký hằng ngày"
        constraints = [
            UniqueConstraint(fields=["task", "log_date"], name="uq_daily_log_task_date"),
            CheckConstraint(condition=Q(progress__gte=0, progress__lte=100), name="ck_daily_log_progress"),
        ]

    def __str__(self) -> str:
        return f"{self.task.code} ({self.log_date}) — {self.progress}%"


class TaskComment(models.Model):
    task = models.ForeignKey(
        WorkNode,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="Đầu việc",
    )
    comment_type = models.CharField(
        "Loại trao đổi",
        max_length=20,
        choices=CommentType.choices,
        default=CommentType.NOTE,
    )
    content = models.TextField("Nội dung", blank=True, default="")
    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="task_comments",
        verbose_name="Người gửi",
    )
    is_resolved = models.BooleanField("Đã xử lý vướng mắc", default=False)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_comments",
        verbose_name="Người gỡ vướng",
    )
    resolved_at = models.DateTimeField("Thời điểm gỡ vướng", null=True, blank=True)
    created_at = models.DateTimeField("Thời điểm gửi", auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "Trao đổi đầu việc"
        verbose_name_plural = "Trao đổi đầu việc"

    def __str__(self) -> str:
        return f"[{self.get_comment_type_display()}] {self.task.code}"


class Attachment(models.Model):
    node = models.ForeignKey(
        WorkNode,
        on_delete=models.CASCADE,
        related_name="attachments",
        verbose_name="Mục công việc",
    )
    comment = models.ForeignKey(
        TaskComment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attachments",
        verbose_name="Tin trao đổi kèm theo",
    )
    original_name = models.CharField("Tên tệp gốc", max_length=255)
    storage_key = models.CharField("Khóa lưu trữ", max_length=120, unique=True)
    mime_type = models.CharField("Định dạng MIME", max_length=120)
    size_bytes = models.PositiveIntegerField("Dung lượng (byte)")
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_attachments",
        verbose_name="Người tải lên",
    )
    created_at = models.DateTimeField("Thời điểm tải lên", auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "Tệp đính kèm"
        verbose_name_plural = "Tệp đính kèm"

    def __str__(self) -> str:
        return self.original_name

    @property
    def is_comment_attachment(self) -> bool:
        return self.comment_id is not None

    @property
    def extension(self) -> str:
        import os
        return os.path.splitext(self.original_name or "")[1].lower()

    @property
    def is_previewable(self) -> bool:
        return self.extension in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf", ".xlsx", ".docx"}

    @property
    def size_display(self) -> str:
        if self.size_bytes < 1024:
            return f"{self.size_bytes} B"
        if self.size_bytes < 1024 * 1024:
            return f"{self.size_bytes / 1024:.1f} KB"
        return f"{self.size_bytes / (1024 * 1024):.1f} MB"


class WeeklyReport(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="weekly_reports",
        verbose_name="Người viết",
    )
    week_start = models.DateField("Ngày Thứ Hai đầu tuần")
    week_end = models.DateField("Ngày Chủ Nhật cuối tuần")
    updated_at = models.DateTimeField("Cập nhật gần nhất", auto_now=True)

    class Meta:
        ordering = ["-week_start", "user__full_name"]
        verbose_name = "Báo cáo tuần"
        verbose_name_plural = "Báo cáo tuần"
        constraints = [
            UniqueConstraint(fields=["user", "week_start"], name="uq_weekly_report_user_week"),
        ]

    def __str__(self) -> str:
        return f"{self.user.username} ({self.week_start} → {self.week_end})"


class WeeklyReportItem(models.Model):
    report = models.ForeignKey(
        WeeklyReport,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="Báo cáo tuần",
    )
    sort_order = models.PositiveSmallIntegerField("Thứ tự", default=0)
    task_name = models.CharField("Tên công việc", max_length=200)
    result = models.CharField("Kết quả đạt được", max_length=500, blank=True, default="")
    status = models.CharField(
        "Trạng thái",
        max_length=20,
        choices=WeeklyStatus.choices,
        default=WeeklyStatus.NOT_STARTED,
    )
    issues = models.CharField("Vướng mắc / Đề xuất", max_length=500, blank=True, default="")

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "Dòng báo cáo tuần"
        verbose_name_plural = "Dòng báo cáo tuần"

    def __str__(self) -> str:
        return self.task_name


class AuditLog(models.Model):
    entity_type = models.CharField("Loại đối tượng", max_length=40, db_index=True)
    entity_id = models.CharField("Mã đối tượng", max_length=64, db_index=True)
    action = models.CharField("Hành động", max_length=40, db_index=True)
    summary = models.CharField("Diễn giải tiếng Việt", max_length=500, blank=True, default="")
    before_data = models.JSONField("Dữ liệu trước", null=True, blank=True)
    after_data = models.JSONField("Dữ liệu sau", null=True, blank=True)
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="Người thực hiện",
    )
    actor_username = models.CharField("Tài khoản thực hiện", max_length=60, blank=True, default="")
    ip_address = models.CharField("Địa chỉ IP", max_length=64, blank=True, default="")
    user_agent = models.CharField("Thiết bị / Trình duyệt", max_length=300, blank=True, default="")
    created_at = models.DateTimeField("Thời điểm", default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Hồ sơ lịch sử (Audit Log)"
        verbose_name_plural = "Hồ sơ lịch sử (Audit Log)"

    def __str__(self) -> str:
        return f"[{self.action}] {self.entity_type}#{self.entity_id} — {self.actor_username}"


class Notification(models.Model):
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Người nhận",
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_notifications",
        verbose_name="Người thao tác",
    )
    node = models.ForeignKey(
        WorkNode,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
        verbose_name="Mục công việc",
    )
    kind = models.CharField(
        "Loại thông báo",
        max_length=20,
        choices=NotificationKind.choices,
    )
    title = models.CharField("Nội dung chính", max_length=255)
    excerpt = models.CharField("Trích dẫn bổ sung", max_length=300, blank=True, default="")
    target_url = models.CharField("Đường dẫn điều hướng", max_length=300, default="/")
    is_read = models.BooleanField("Đã đọc", default=False, db_index=True)
    created_at = models.DateTimeField("Thời điểm", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Thông báo"
        verbose_name_plural = "Thông báo"
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.get_kind_display()}] -> {self.recipient.username}: {self.title[:60]}"

