"""Một nguồn công thức nghiệp vụ duy nhất (Quá hạn, Vướng mắc, Kế hoạch, Sắp xếp — Đặc tả 5.4)."""

from datetime import date

from django.db.models import Q

from core.constants import Level, PRIORITY_ORDER, STATUS_SORT_ORDER, Status
from core.dates import today_vn


def is_open_status(status: str) -> bool:
    """Việc đang mở: khác Đã xong và khác Chờ duyệt (Đặc tả 5.4.2)."""
    return status not in (Status.DONE, Status.PENDING_REVIEW)


def is_overdue(node, ref_date: date | None = None) -> bool:
    """
    Quá hạn: Hạn chót < Hôm nay VÀ Đang mở (Đặc tả 5.2.3 & 5.4.2).
    Ngoại lệ công bằng: Đầu việc đang Chờ duyệt KHÔNG bị tính quá hạn!
    """
    today = ref_date or today_vn()
    return bool(node.due_date and node.due_date < today and is_open_status(node.status))


def overdue_q(ref_date: date | None = None) -> Q:
    today = ref_date or today_vn()
    return Q(due_date__lt=today) & ~Q(status__in=[Status.DONE, Status.PENDING_REVIEW])


def is_due_today_or_overdue(node, ref_date: date | None = None) -> bool:
    today = ref_date or today_vn()
    return bool(node.due_date and node.due_date <= today and is_open_status(node.status))


def days_remaining(node, ref_date: date | None = None) -> int | None:
    if not node.due_date:
        return None
    today = ref_date or today_vn()
    return (node.due_date - today).days


def needs_support(node) -> bool:
    """
    Cần hỗ trợ / Đang có vướng mắc (Đặc tả 5.4.2 & Tình huống biên #5):
    Chưa Đã xong VÀ (trạng thái Đang vướng HOẶC có ghi chú vướng mắc HOẶC cảnh báo điểm nghẽn T2).
    """
    if node.status == Status.DONE:
        return False
    return (
        node.status == Status.BLOCKED
        or bool((node.blocker_note or "").strip())
        or (node.level == Level.PHASE and bool((node.bottleneck_alert or "").strip()))
    )


def needs_support_q() -> Q:
    return ~Q(status=Status.DONE) & (
        Q(status=Status.BLOCKED)
        | ~Q(blocker_note="")
        | (Q(level=Level.PHASE) & ~Q(bottleneck_alert=""))
    )


def planned_progress(start_date: date | None, due_date: date | None, ref_date: date | None = None) -> int | None:
    """Tiến độ kế hoạch tính cả 2 đầu ngày (Đặc tả 5.4.3)."""
    if not start_date or not due_date or start_date > due_date:
        return None
    today = ref_date or today_vn()
    if today < start_date:
        return 0
    if today >= due_date:
        return 100
    elapsed = (today - start_date).days + 1
    total = (due_date - start_date).days + 1
    return round((elapsed / total) * 100)


def schedule_lag(node, ref_date: date | None = None) -> int | None:
    """Độ chậm kế hoạch = Tiến độ kế hoạch - Tiến độ thực tế (chỉ tính cho mục đang mở)."""
    if not is_open_status(node.status):
        return None
    planned = planned_progress(node.start_date, node.due_date, ref_date)
    if planned is None:
        return None
    return planned - int(node.progress or 0)


def task_daily_sort_key(node):
    """Hạn chót tăng dần (chưa đặt hạn xuống cuối) → Ưu tiên cao hơn lên trước → Mã tăng dần."""
    has_no_due = 1 if node.due_date is None else 0
    due_val = node.due_date or date.max
    prio_val = PRIORITY_ORDER.get(node.priority, 99)
    return (has_no_due, due_val, prio_val, (node.code or "").lower(), node.id or 0)


def team_sort_key(node, sort_by: str = "due"):
    """Sắp xếp bảng Giao việc nhóm (Đặc tả 7.3)."""
    prio_val = PRIORITY_ORDER.get(node.priority, 99)
    code_val = (node.code or "").lower()
    if sort_by == "owner":
        owner_name = (node.owner.full_name if node.owner_id else "").lower()
        return (owner_name, prio_val, code_val)
    if sort_by == "status":
        st_rank = 1 if needs_support(node) else STATUS_SORT_ORDER.get(node.status, 9)
        return (st_rank, prio_val, code_val)
    if sort_by == "progress":
        return (node.progress, prio_val, code_val)
    return task_daily_sort_key(node)


def get_client_ip(request) -> str:
    if request is None:
        return ""
    cf_ip = request.META.get("HTTP_CF_CONNECTING_IP")
    if cf_ip:
        return cf_ip.strip()
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return (request.META.get("REMOTE_ADDR") or "").strip()


def get_user_agent(request) -> str:
    if request is None:
        return ""
    return (request.META.get("HTTP_USER_AGENT") or "")[:300]
