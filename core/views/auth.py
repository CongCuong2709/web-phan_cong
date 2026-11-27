"""Xác thực: Đăng nhập, Đăng xuất, Đổi mật khẩu trên màn hình đăng nhập & Rate limit IP (Đặc tả 6)."""

from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core import rules, services
from core.models import User
from core.views.helpers import redirect_to_user_default

RATE_LIMIT_MAX = 15
RATE_LIMIT_WINDOW_SEC = 15 * 60


def _is_rate_limited(request, scope: str) -> bool:
    ip = rules.get_client_ip(request) or "unknown"
    key = f"tag:rl:{scope}:{ip}"
    count = cache.get(key, 0)
    return count >= RATE_LIMIT_MAX


def _bump_rate_limit(request, scope: str) -> None:
    ip = rules.get_client_ip(request) or "unknown"
    key = f"tag:rl:{scope}:{ip}"
    count = cache.get(key, 0)
    cache.set(key, count + 1, RATE_LIMIT_WINDOW_SEC)


def _clear_rate_limit(request, scope: str) -> None:
    ip = rules.get_client_ip(request) or "unknown"
    cache.delete(f"tag:rl:{scope}:{ip}")


@require_GET
def home_redirect(request):
    if not request.user.is_authenticated:
        return redirect("/login/")
    return redirect_to_user_default(request.user)


@require_GET
def health_check(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    return JsonResponse({"status": "ok"})


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect_to_user_default(request.user)

    mode = request.GET.get("mode", "login")
    prefill_username = (request.GET.get("u") or "").strip()
    success_msg = "Đổi mật khẩu thành công. Vui lòng đăng nhập bằng mật khẩu mới." if request.GET.get("changed") == "1" else ""
    error_msg = ""
    next_url = request.POST.get("next") or request.GET.get("next") or ""

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        prefill_username = username

        if _is_rate_limited(request, "login"):
            error_msg = "Bạn đã thử đăng nhập quá nhiều lần. Vui lòng chờ 15 phút rồi thử lại."
        elif not username or not password:
            error_msg = "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu."
        else:
            user = authenticate(request, username=username, password=password)
            if user is None:
                _bump_rate_limit(request, "login")
                # Thông báo chung, không lộ tài khoản có tồn tại hay không (Đặc tả 6.1)
                error_msg = "Sai tài khoản hoặc mật khẩu."
            else:
                _clear_rate_limit(request, "login")
                login(request, user)
                # Hạn phiên cố định 7 ngày (604800 giây)
                request.session.set_expiry(7 * 24 * 60 * 60)
                services.record_audit(
                    entity_type="auth",
                    entity_id=user.id,
                    action="login",
                    summary=f"{user.username} đăng nhập hệ thống",
                    actor=user,
                    request=request,
                )
                if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                    return redirect(next_url)
                return redirect_to_user_default(user)

    return render(
        request,
        "auth/login.html",
        {
            "mode": mode,
            "prefill_username": prefill_username,
            "error_msg": error_msg,
            "success_msg": success_msg,
            "next_url": next_url,
        },
    )


@require_POST
def change_password_public_view(request):
    """Đổi mật khẩu ngay trên màn hình đăng nhập (Đặc tả 6.3)."""
    username = (request.POST.get("username") or "").strip()
    current_password = request.POST.get("current_password") or ""
    new_password = request.POST.get("new_password") or ""
    confirm_password = request.POST.get("confirm_password") or ""

    error_msg = ""
    if _is_rate_limited(request, "change_pw"):
        error_msg = "Bạn đã thử quá nhiều lần. Vui lòng chờ 15 phút rồi thử lại."
    elif not username or not current_password or not new_password or not confirm_password:
        error_msg = "Vui lòng điền đầy đủ cả 4 trường thông tin."
    elif new_password != confirm_password:
        error_msg = "Mật khẩu mới và xác nhận mật khẩu mới không trùng khớp."
    elif new_password == current_password:
        error_msg = "Mật khẩu mới phải khác mật khẩu hiện tại."
    else:
        user = User.objects.filter(username__iexact=username, is_active=True).first()
        if user is None or not user.check_password(current_password):
            _bump_rate_limit(request, "change_pw")
            error_msg = "Sai tài khoản hoặc mật khẩu hiện tại."
        else:
            _clear_rate_limit(request, "change_pw")
            # Chỉ đổi mật khẩu — KHÔNG xoay session_token để giữ phiên thiết bị khác (Đặc tả 6.3)
            user.set_password(new_password)
            user.save(update_fields=["password", "updated_at"])
            services.record_audit(
                entity_type="auth",
                entity_id=user.id,
                action="change_password",
                summary=f"{user.username} đổi mật khẩu tài khoản",
                actor=user,
                request=request,
            )
            return redirect(f"/login/?changed=1&u={user.username}")

    return render(
        request,
        "auth/login.html",
        {
            "mode": "change_password",
            "prefill_username": username,
            "error_msg": error_msg,
            "success_msg": "",
            "next_url": "",
        },
        status=400,
    )


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        user = request.user
        services.record_audit(
            entity_type="auth",
            entity_id=user.id,
            action="logout",
            summary=f"{user.username} đăng xuất hệ thống",
            actor=user,
            request=request,
        )
        logout(request)
    return redirect("/login/")
