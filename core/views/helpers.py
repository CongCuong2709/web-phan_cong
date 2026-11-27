"""Tiện ích chung cho views: bảo vệ phiên HTMX (không làm mất form khi 401), toast và thông báo lỗi."""

import json
from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect

from core import policy


def is_htmx(request) -> bool:
    return request.headers.get("HX-Request") == "true"


def tag_login_required(view_func):
    """
    Bảo vệ đăng nhập thân thiện với Đặc tả 11.7:
    - Truy cập trang thường: chuyển hướng về /login/?next=...
    - Yêu cầu HTMX/fetch khi hết phiên: trả 401 + toast rõ ràng, KHÔNG xóa dữ liệu biểu mẫu đang nhập!
    """

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_authenticated:
            return view_func(request, *args, **kwargs)
        if is_htmx(request) or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            resp = HttpResponse(status=401)
            set_htmx_toast(
                resp,
                "error",
                "Phiên đăng nhập đã hết hạn (quá 7 ngày). Dữ liệu đang nhập vẫn được giữ — hãy đăng nhập lại ở tab mới rồi bấm lưu lại.",
            )
            return resp
        next_url = request.get_full_path()
        return redirect(f"{settings.LOGIN_URL}?{urlencode({'next': next_url})}")

    return _wrapped


def redirect_to_user_default(user):
    tab_urls = {
        "tree": "/tree/",
        "team": "/team/",
        "my_tasks": "/my-tasks/",
        "reports": "/reports/",
    }
    return redirect(tab_urls[policy.default_tab_for_user(user)])


def first_error_message(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        if hasattr(exc, "messages") and exc.messages:
            return str(exc.messages[0])
    return str(exc) or "Đã xảy ra lỗi khi xử lý yêu cầu."


def set_htmx_toast(response: HttpResponse, toast_type: str, message: str, extra_triggers: dict | None = None):
    payload = {"tagToast": {"type": toast_type, "message": message}}
    if extra_triggers:
        payload.update(extra_triggers)
    # Bắt buộc ensure_ascii=True để HTTP header luôn thuần ASCII (tránh Django MIME-encode =?utf-8?b? làm HTMX không JSON.parse được!)
    response["HX-Trigger"] = json.dumps(payload, ensure_ascii=True)
    return response


def htmx_error_response(message: str, status: int = 400) -> HttpResponse:
    """Trả lỗi rõ ràng mà không ghi đè mất biểu mẫu hiện tại."""
    resp = HttpResponse(status=status)
    resp["HX-Reswap"] = "none"
    return set_htmx_toast(resp, "error", message)


def json_error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message}, status=status)
