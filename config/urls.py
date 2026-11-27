from django.contrib import admin
from django.urls import path

from core.views import attachments, auth, modals, my_tasks, notifications, pwa, reports, team, tree

urlpatterns = [
    path("", auth.home_redirect, name="home"),
    path("health/", auth.health_check, name="health"),
    path("admin/", admin.site.urls),
    # PWA root assets
    path("manifest.json", pwa.pwa_manifest_view, name="pwa_manifest"),
    path("sw.js", pwa.pwa_sw_view, name="pwa_sw"),
    # Xác thực
    path("login/", auth.login_view, name="login"),
    path("change-password/", auth.change_password_public_view, name="change_password"),
    path("logout/", auth.logout_view, name="logout"),
    # Hộp thông báo Cấp 1 trên nút Chuông
    path("notifications/bell/", notifications.bell_badge_view, name="bell_badge"),
    path("notifications/list/", notifications.notification_list_view, name="notification_list"),
    path("notifications/<int:notif_id>/open/", notifications.notification_open_view, name="notification_open"),
    path("notifications/read-all/", notifications.notification_read_all_view, name="notification_read_all"),
    # 4 Không gian làm việc chính
    path("tree/", tree.tree_view, name="tree"),
    path("team/", team.team_view, name="team"),
    path("my-tasks/", my_tasks.my_tasks_view, name="my_tasks"),
    path("my-tasks/<int:task_id>/daily-log/", my_tasks.save_daily_log_view, name="save_daily_log"),
    path("my-tasks/daily-logs/batch/", my_tasks.save_daily_logs_batch_view, name="save_daily_logs_batch"),
    path("daily-logs/<int:log_id>/delete/", my_tasks.delete_daily_log_view, name="delete_daily_log"),
    # Báo cáo (3 phân hệ)
    path("reports/", reports.reports_index_view, name="reports"),
    path("reports/overview/", reports.overview_report_view, name="report_overview"),
    path("reports/my-weekly/", reports.my_weekly_report_view, name="report_my_weekly"),
    path("reports/summary/", reports.weekly_summary_view, name="report_summary"),
    path("reports/summary/<int:target_user_id>/", reports.weekly_detail_readonly_view, name="report_weekly_detail"),
    # Hộp thoại Tạo/Giao việc & Chi tiết 2 cột + hành động nghiệp vụ
    path("nodes/create-form/", modals.create_modal_view, name="node_create_form"),
    path("nodes/create/", modals.create_node_submit_view, name="node_create"),
    path("nodes/<int:node_id>/detail/", modals.detail_modal_view, name="node_detail"),
    path("nodes/<int:node_id>/edit/", modals.edit_node_submit_view, name="node_edit"),
    path("nodes/<int:node_id>/action/<str:action>/", modals.node_action_view, name="node_action"),
    # Tệp đính kèm bảo mật (xem trực tiếp tab mới & tải về đều kiểm quyền)
    path("nodes/<int:node_id>/attachments/upload/", attachments.upload_assignment_attachment_view, name="attachment_upload"),
    path("attachments/<int:att_id>/view/", attachments.preview_attachment_view, name="attachment_view"),
    path("attachments/<int:att_id>/download/", attachments.download_attachment_view, name="attachment_download"),
    path("attachments/<int:att_id>/delete/", attachments.delete_attachment_view, name="attachment_delete"),
]
