"""Views xử lý Hộp Thông báo Cấp 1 (Chuông, danh sách, đánh dấu đã đọc, điều hướng an toàn)."""

from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from core import policy
from core.models import Notification
from core.views.helpers import (
    redirect_to_user_default,
    set_htmx_toast,
    tag_login_required,
)


@tag_login_required
@require_GET
def bell_badge_view(request):
    """Chỉ trả mảnh số chưa đọc trên nút Chuông (không đóng hộp thả xuống đang mở)."""
    unread = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return render(request, "partials/_bell.html", {"nav_unread_count": unread})


@tag_login_required
@require_GET
def notification_list_view(request):
    """Danh sách tối đa 30 thông báo gần nhất trong hộp thả xuống của nút Chuông."""
    only_unread = request.GET.get("unread") == "1"
    qs = Notification.objects.filter(recipient=request.user).select_related("actor", "node")
    unread_count = qs.filter(is_read=False).count()
    if only_unread:
        qs = qs.filter(is_read=False)
    items = list(qs[:30])
    return render(
        request,
        "partials/_notifications_dropdown.html",
        {
            "items": items,
            "unread_count": unread_count,
            "only_unread": only_unread,
        },
    )


@tag_login_required
@require_GET
def notification_open_view(request, notif_id: int):
    """Đánh dấu đã đọc 1 thông báo và điều hướng thẳng tới đúng màn hình + Hộp thoại Chi tiết."""
    notif = get_object_or_404(
        Notification.objects.select_related("node__parent", "node__project", "node__phase", "node__department"),
        pk=notif_id,
        recipient=request.user,
    )
    if not notif.is_read:
        notif.is_read = True
        notif.save(update_fields=["is_read"])

    # Kiểm tra an toàn: nếu mục công việc đã bị xóa hoặc lưu trữ (người nhận không còn quyền xem)
    if notif.node is None or not policy.can_view_node(request.user, notif.node):
        default_resp = redirect_to_user_default(request.user)
        sep = "&" if "?" in default_resp["Location"] else "?"
        return redirect(f"{default_resp['Location']}{sep}notice=unavailable")

    return redirect(notif.target_url or "/")


@tag_login_required
@require_POST
def notification_read_all_view(request):
    """Đánh dấu tất cả thông báo chưa đọc của người dùng hiện tại là đã đọc."""
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    only_unread = request.POST.get("unread") == "1"
    qs = Notification.objects.filter(recipient=request.user).select_related("actor", "node")
    if only_unread:
        qs = qs.filter(is_read=False)
    resp = render(
        request,
        "partials/_notifications_dropdown.html",
        {
            "items": list(qs[:30]),
            "unread_count": 0,
            "only_unread": only_unread,
        },
    )
    return set_htmx_toast(
        resp,
        "success",
        "Đã đánh dấu toàn bộ thông báo là đã đọc.",
        extra_triggers={"tagRefreshBell": True},
    )
