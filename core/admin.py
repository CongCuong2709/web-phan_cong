"""Django Admin Việt hóa gọn cho Quản trị hệ thống (/admin)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from core.models import (
    Attachment,
    AuditLog,
    DailyLog,
    Department,
    Notification,
    TaskComment,
    User,
    UserDepartment,
    WeeklyReport,
    WorkNode,
)

admin.site.site_header = "Quản trị Hệ thống TAG"
admin.site.site_title = "Quản trị TAG"
admin.site.index_title = "Bảng điều khiển Quản trị hệ thống"


class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("username", "full_name", "role", "job_title", "email")


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


class UserDepartmentInline(admin.TabularInline):
    model = UserDepartment
    extra = 1
    verbose_name = "Phòng ban trực thuộc"
    verbose_name_plural = "Phòng ban trực thuộc & Chức vụ Trưởng phòng"


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("sort_order", "code", "name")
    ordering = ("sort_order", "code")
    search_fields = ("code", "name")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm
    inlines = [UserDepartmentInline]
    list_display = ("username", "full_name", "role_display", "job_title", "is_active", "updated_at")
    list_filter = ("role", "is_active", "user_departments__department", "user_departments__is_head")
    search_fields = ("username", "full_name", "job_title", "email")
    ordering = ("full_name", "username")

    fieldsets = (
        ("Tài khoản & Mật khẩu", {"fields": ("username", "password")}),
        ("Hồ sơ nhân sự", {"fields": ("full_name", "email", "role", "job_title", "initials", "avatar_url")}),
        ("Trạng thái & Quyền hệ thống", {"fields": ("is_active", "is_staff", "is_superuser")}),
    )
    add_fieldsets = (
        (
            "Tạo tài khoản nhân sự mới",
            {
                "classes": ("wide",),
                "fields": ("username", "full_name", "role", "job_title", "password1", "password2", "is_active"),
            },
        ),
    )

    @admin.display(description="Vai trò hiển thị")
    def role_display(self, obj: User) -> str:
        return obj.role_display_label


@admin.register(WorkNode)
class WorkNodeAdmin(admin.ModelAdmin):
    list_display = ("code", "level", "title", "department", "owner", "status", "progress", "due_date", "archived_at")
    list_filter = ("level", "status", "department", "archived_at")
    search_fields = ("code", "title", "owner__full_name", "owner__username")
    raw_id_fields = ("parent", "project", "phase", "owner", "created_by", "assigned_by")


@admin.register(DailyLog)
class DailyLogAdmin(admin.ModelAdmin):
    list_display = ("task", "log_date", "progress", "author", "updated_at")
    list_filter = ("log_date",)
    search_fields = ("task__code", "task__title", "author__full_name")


@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ("task", "comment_type", "author", "is_resolved", "created_at")
    list_filter = ("comment_type", "is_resolved")
    readonly_fields = ("task", "comment_type", "content", "author", "created_at")

    def has_delete_permission(self, request, obj=None):
        # Dòng trao đổi bất biến (Đặc tả 5.4.2)
        return False


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "node", "comment", "size_bytes", "uploaded_by", "created_at")
    search_fields = ("original_name", "node__code")


@admin.register(WeeklyReport)
class WeeklyReportAdmin(admin.ModelAdmin):
    list_display = ("user", "week_start", "week_end", "updated_at")
    list_filter = ("week_start",)
    search_fields = ("user__full_name", "user__username")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "entity_type", "entity_id", "actor_username", "ip_address", "summary")
    list_filter = ("action", "entity_type")
    search_fields = ("actor_username", "entity_id", "summary", "ip_address")
    readonly_fields = (
        "entity_type",
        "entity_id",
        "action",
        "summary",
        "before_data",
        "after_data",
        "actor",
        "actor_username",
        "ip_address",
        "user_agent",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "recipient", "kind", "title", "is_read")
    list_filter = ("kind", "is_read")
    search_fields = ("recipient__username", "recipient__full_name", "title")

