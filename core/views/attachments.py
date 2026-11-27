"""Upload / Download / Xóa tệp đính kèm có kiểm soát phân quyền nghiêm ngặt (Đặc tả 9.1)."""

from urllib.parse import quote

from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from core import files as file_service
from core import policy, services
from core.models import Attachment, WorkNode
from core.views.helpers import (
    first_error_message,
    htmx_error_response,
    set_htmx_toast,
    tag_login_required,
)
from core.views.modals import _render_detail_context


@tag_login_required
@require_POST
def upload_assignment_attachment_view(request, node_id: int):
    node = get_object_or_404(
        WorkNode.objects.select_related("parent", "project", "phase", "owner", "assigned_by", "department"),
        pk=node_id,
    )
    uploaded_files = request.FILES.getlist("files")
    if not uploaded_files:
        return htmx_error_response("Vui lòng chọn ít nhất một tệp để tải lên.")

    try:
        atts = services.add_assignment_attachments(request.user, node, uploaded_files, request=request)
    except (services.DomainError, PermissionDenied) as exc:
        return htmx_error_response(first_error_message(exc), status=403 if isinstance(exc, PermissionDenied) else 400)

    ctx = _render_detail_context(request, node, tab="comments")
    resp = render(request, "modals/_detail_modal.html", ctx)
    return set_htmx_toast(resp, "success", f"Đã tải lên {len(atts)} tệp đính kèm.", extra_triggers={"tagRefresh": True})


@tag_login_required
@require_GET
def preview_attachment_view(request, att_id: int):
    """
    Mở xem trực tiếp tệp trên 1 tab Chrome mới (vẫn kiểm quyền 100% — chống leak!):
    - Ảnh & PDF: trả Content-Disposition: inline để trình duyệt hiển thị trực tiếp.
    - Excel (.xlsx) & Word (.docx): render giao diện xem nhanh HTML nội bộ 100%.
    - Định dạng khác (.doc/.xls/.pptx): chuyển sang tải về.
    """
    att = get_object_or_404(
        Attachment.objects.select_related("node__parent", "node__project", "node__phase", "node__department"),
        pk=att_id,
    )
    if not policy.can_view_node(request.user, att.node):
        raise PermissionDenied("Bạn không có quyền xem tệp đính kèm của mục công việc này.")

    path = file_service.attachment_file_path(att.storage_key)
    if not path.exists():
        raise Http404("Tệp đính kèm không còn tồn tại trên máy chủ.")

    ext = att.extension
    if ext in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf"}:
        encoded_name = quote(att.original_name)
        resp = FileResponse(
            open(path, "rb"),
            content_type=att.mime_type or "application/octet-stream",
        )
        resp["Content-Disposition"] = f"inline; filename*=UTF-8''{encoded_name}"
        resp["X-Content-Type-Options"] = "nosniff"
        if ext != ".pdf":
            resp["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
        return resp

    if ext == ".xlsx":
        try:
            sheet_idx = int(request.GET.get("sheet", "0"))
        except ValueError:
            sheet_idx = 0
        try:
            xlsx_data = file_service.parse_xlsx_preview(path, sheet_index=sheet_idx)
            parse_error = ""
        except Exception:
            xlsx_data = None
            parse_error = "Không thể đọc cấu trúc bảng tính của tệp này. Vui lòng bấm Tải về để mở bằng Excel."
        return render(
            request,
            "attachments/office_preview.html",
            {
                "att": att,
                "preview_kind": "xlsx",
                "xlsx": xlsx_data,
                "parse_error": parse_error,
            },
        )

    if ext == ".docx":
        try:
            docx_blocks = file_service.parse_docx_preview(path)
            parse_error = ""
        except Exception:
            docx_blocks = []
            parse_error = "Không thể đọc cấu trúc văn bản của tệp này. Vui lòng bấm Tải về để mở bằng Word."
        return render(
            request,
            "attachments/office_preview.html",
            {
                "att": att,
                "preview_kind": "docx",
                "docx_blocks": docx_blocks,
                "parse_error": parse_error,
            },
        )

    return download_attachment_view(request, att_id)


@tag_login_required
@require_GET
def download_attachment_view(request, att_id: int):
    att = get_object_or_404(
        Attachment.objects.select_related("node__parent", "node__project", "node__phase", "node__department"),
        pk=att_id,
    )
    # Bắt buộc kiểm tra quyền xem mục công việc trước khi tải tệp (Đặc tả 9.1 — chống file leak!)
    if not policy.can_view_node(request.user, att.node):
        raise PermissionDenied("Bạn không có quyền tải tệp đính kèm của mục công việc này.")

    path = file_service.attachment_file_path(att.storage_key)
    if not path.exists():
        raise Http404("Tệp đính kèm không còn tồn tại trên máy chủ.")

    encoded_name = quote(att.original_name)
    resp = FileResponse(
        open(path, "rb"),
        content_type=att.mime_type or "application/octet-stream",
    )
    resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_name}"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@tag_login_required
@require_POST
def delete_attachment_view(request, att_id: int):
    att = get_object_or_404(
        Attachment.objects.select_related("node__parent", "node__project", "node__phase", "node__owner", "node__assigned_by", "node__department"),
        pk=att_id,
    )
    node = att.node
    try:
        services.delete_attachment(request.user, att, request=request)
    except PermissionDenied as exc:
        return htmx_error_response(first_error_message(exc), status=403)

    ctx = _render_detail_context(request, node, tab="comments")
    resp = render(request, "modals/_detail_modal.html", ctx)
    return set_htmx_toast(resp, "success", "Đã xóa tệp đính kèm.", extra_triggers={"tagRefresh": True})
