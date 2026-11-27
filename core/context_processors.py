"""Context processor cung cấp thanh điều hướng rút gọn và số lượng cần hỗ trợ."""

from core import policy, rules
from core.dates import today_vn
from core.models import Notification


def tag_navigation(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {"today_vn": today_vn()}

    can_team = policy.can_see_team_tab(user)
    support_count = 0
    if can_team:
        support_count = (
            policy.visible_team_tasks_queryset(user)
            .filter(rules.needs_support_q())
            .count()
        )
    unread_count = Notification.objects.filter(recipient=user, is_read=False).count()

    tabs = []
    tab_meta = {
        "tree": ("Cây công việc", "/tree/"),
        "team": ("Giao việc nhóm", "/team/"),
        "my_tasks": ("Việc của tôi", "/my-tasks/"),
        "reports": ("Báo cáo", "/reports/"),
    }
    for key in policy.allowed_tabs_for_user(user):
        label, url = tab_meta[key]
        tabs.append(
            {
                "key": key,
                "label": label,
                "url": url,
                "badge": support_count if key == "team" and support_count > 0 else 0,
            }
        )

    return {
        "today_vn": today_vn(),
        "nav_tabs": tabs,
        "nav_can_team": can_team,
        "nav_support_count": support_count,
        "nav_unread_count": unread_count,
        "nav_default_url": tab_meta[policy.default_tab_for_user(user)][1],
        "nav_role_label": user.role_display_label,
        "nav_dept_codes": ", ".join(user.department_codes) or "—",
    }
