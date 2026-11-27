"""Xác thực không phân biệt chữ hoa/thường và tự cắt khoảng trắng đầu cuối (Đặc tả 6.1)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

User = get_user_model()


class CaseInsensitiveModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        cleaned = str(username).strip()
        if not cleaned:
            return None
        try:
            user = User.objects.get(username__iexact=cleaned)
        except User.DoesNotExist:
            # Chạy băm giả để giảm chênh lệch thời gian phản hồi
            User().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
