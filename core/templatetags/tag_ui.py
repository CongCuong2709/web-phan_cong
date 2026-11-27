"""Template tags chuẩn hiển thị tiếng Việt, ngày VN, huy hiệu trạng thái & ưu tiên."""

from django import template
from django.utils.html import format_html

from core import rules
from core.constants import Priority, Status, WeeklyStatus
from core.dates import format_date_vn, format_datetime_vn, format_short_date_vn

register = template.Library()

STATUS_BADGE_CLASS = {
    Status.NOT_STARTED: "badge-ghost",
    Status.IN_PROGRESS: "badge-info badge-soft",
    Status.PENDING_REVIEW: "badge-warning badge-soft",
    Status.BLOCKED: "badge-error badge-soft",
    Status.DONE: "badge-success badge-soft",
}

PRIORITY_BADGE_CLASS = {
    Priority.URGENT: "badge-error badge-soft",
    Priority.HIGH: "badge-warning badge-soft",
    Priority.NORMAL: "badge-ghost",
    Priority.LOW: "badge-ghost",
}

WEEKLY_STATUS_BADGE_CLASS = {
    WeeklyStatus.DONE: "badge-success badge-soft",
    WeeklyStatus.IN_PROGRESS: "badge-info badge-soft",
    WeeklyStatus.NOT_STARTED: "badge-ghost",
    WeeklyStatus.BLOCKED: "badge-error badge-soft",
}


@register.filter
def date_vn(value):
    return format_date_vn(value)


@register.filter
def short_date_vn(value):
    return format_short_date_vn(value)


@register.filter
def datetime_vn(value):
    return format_datetime_vn(value)


@register.filter
def is_node_overdue(node):
    return rules.is_overdue(node)


@register.filter
def is_node_support(node):
    return rules.needs_support(node)


@register.filter
def node_days_left(node):
    return rules.days_remaining(node)


@register.simple_tag
def status_badge(status_value):
    try:
        label = Status(status_value).label
    except ValueError:
        label = status_value
    cls = STATUS_BADGE_CLASS.get(status_value, "badge-ghost")
    return format_html('<span class="badge badge-sm {} font-semibold whitespace-nowrap">{}</span>', cls, label)


@register.simple_tag
def priority_badge(priority_value, compact=False):
    if compact and priority_value in (Priority.NORMAL, Priority.LOW, "", None):
        return ""
    try:
        label = Priority(priority_value).label
    except ValueError:
        return ""
    cls = PRIORITY_BADGE_CLASS.get(priority_value, "badge-ghost")
    return format_html('<span class="badge badge-sm {} font-semibold whitespace-nowrap">{}</span>', cls, label)


@register.simple_tag
def weekly_status_badge(status_value):
    try:
        label = WeeklyStatus(status_value).label
    except ValueError:
        label = status_value
    cls = WEEKLY_STATUS_BADGE_CLASS.get(status_value, "badge-ghost")
    return format_html('<span class="badge badge-sm {} font-semibold whitespace-nowrap">{}</span>', cls, label)
