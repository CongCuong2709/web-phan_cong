"""Phục vụ tệp PWA ở đường dẫn gốc để hỗ trợ phạm vi Service Worker toàn ứng dụng."""

from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.http import require_GET


@require_GET
def pwa_manifest_view(request):
    path = Path(settings.BASE_DIR) / "static" / "pwa" / "manifest.json"
    return HttpResponse(path.read_text(encoding="utf-8"), content_type="application/manifest+json; charset=utf-8")


@require_GET
def pwa_sw_view(request):
    path = Path(settings.BASE_DIR) / "static" / "pwa" / "sw.js"
    resp = HttpResponse(path.read_text(encoding="utf-8"), content_type="application/javascript; charset=utf-8")
    resp["Service-Worker-Allowed"] = "/"
    return resp
