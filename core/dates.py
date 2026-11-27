"""Bộ hàm ngày/giờ chuẩn múi giờ Việt Nam Asia/Ho_Chi_Minh (Đặc tả 5.2.3 & 9.2)."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def today_vn() -> date:
    """Trả về ngày hiện tại theo giờ Việt Nam (tránh lỗi 00:00-07:00 UTC)."""
    return timezone.localdate(timezone=VN_TZ)


def now_vn() -> datetime:
    """Trả về thời điểm hiện tại theo giờ Việt Nam."""
    return timezone.localtime(timezone.now(), timezone=VN_TZ)


def week_bounds_vn(target: date | None = None) -> tuple[date, date]:
    """Trả về cặp (Thứ Hai, Chủ Nhật) của tuần chứa ngày target."""
    ref = target or today_vn()
    monday = ref - timedelta(days=ref.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def format_date_vn(d: date | None) -> str:
    if not d:
        return "—"
    return d.strftime("%d/%m/%Y")


def format_short_date_vn(d: date | None) -> str:
    if not d:
        return "—"
    return d.strftime("%d/%m")


def format_datetime_vn(dt: datetime | None) -> str:
    if not dt:
        return "—"
    local_dt = timezone.localtime(dt, timezone=VN_TZ) if timezone.is_aware(dt) else dt
    return local_dt.strftime("%d/%m/%Y %H:%M")


def parse_iso_date(raw: str | None) -> date | None:
    if not raw or not str(raw).strip():
        return None
    return date.fromisoformat(str(raw).strip())


def month_bounds(year: int, month: int) -> tuple[date, date]:
    first = date(year, month, 1)
    if month == 12:
        next_first = date(year + 1, 1, 1)
    else:
        next_first = date(year, month + 1, 1)
    return first, next_first - timedelta(days=1)
