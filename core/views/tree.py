"""Màn hình 1: Cây công việc 4 tầng + Biểu đồ tiến độ tháng CSS Grid (Đặc tả 7.2 & Rút gọn A.2/A.3/B.3)."""

from datetime import date, timedelta

from django.shortcuts import render
from django.views.decorators.http import require_GET

from core import policy, rules
from core.constants import Level, Priority, Role
from core.dates import format_short_date_vn, month_bounds, today_vn
from core.views.helpers import is_htmx, tag_login_required


def _parse_month(raw: str | None, fallback: date) -> tuple[int, int]:
    if raw and "-" in raw:
        parts = raw.split("-", 1)
        try:
            y, m = int(parts[0]), int(parts[1])
            if 2000 <= y <= 2100 and 1 <= m <= 12:
                return y, m
        except ValueError:
            pass
    return fallback.year, fallback.month


def _shift_month(year: int, month: int, delta: int) -> str:
    m = month + delta
    y = year
    while m < 1:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return f"{y:04d}-{m:02d}"


def _build_tree_rows(nodes_list, search_q: str):
    """Sắp xếp chuẩn quan hệ Cha -> Con (cùng cấp theo Mã tăng dần) & giữ nguyên chuỗi cha khi tìm kiếm."""
    by_id = {n.id: n for n in nodes_list}

    if search_q:
        q_low = search_q.lower()
        matched_ids = set()
        for n in nodes_list:
            owner_name = (n.owner.full_name if n.owner_id else "").lower()
            if (
                q_low in (n.title or "").lower()
                or q_low in (n.code or "").lower()
                or q_low in owner_name
            ):
                matched_ids.add(n.id)
        keep_ids = set(matched_ids)
        for nid in list(matched_ids):
            cur = by_id.get(nid)
            while cur and cur.parent_id and cur.parent_id in by_id:
                keep_ids.add(cur.parent_id)
                cur = by_id.get(cur.parent_id)
        nodes_list = [n for n in nodes_list if n.id in keep_ids]

    children_map: dict[int | None, list] = {}
    for n in nodes_list:
        pid = n.parent_id if n.parent_id in by_id else None
        children_map.setdefault(pid, []).append(n)
    for pid in children_map:
        children_map[pid].sort(key=lambda x: ((x.code or "").lower(), x.id))

    ordered = []

    def dfs(parent_id, depth=0):
        for item in children_map.get(parent_id, []):
            has_children = bool(children_map.get(item.id))
            ordered.append((item, depth, has_children))
            dfs(item.id, depth + 1)

    dfs(None, 0)
    return ordered


def _compute_timeline(node, month_start: date, month_end: date, total_days: int, is_readonly_ctx: bool) -> dict:
    """Tính toán hiển thị thanh tiến độ hoặc nhãn ngoài tháng (KHÔNG vẽ thanh kẹp giả — Đặc tả 7.2)."""
    if not node.start_date and not node.due_date:
        return {"mode": "none"}

    s = node.start_date or node.due_date
    e = node.due_date or node.start_date
    if e < month_start:
        return {"mode": "before", "label": f"← kết thúc {format_short_date_vn(e)}"}
    if s > month_end:
        return {"mode": "after", "label": f"bắt đầu {format_short_date_vn(s)} →"}

    clipped_s = max(s, month_start)
    clipped_e = min(e, month_end)
    start_idx = (clipped_s - month_start).days
    span_days = (clipped_e - clipped_s).days + 1

    left_pct = (start_idx / total_days) * 100
    width_pct = max((span_days / total_days) * 100, (1 / total_days) * 100)

    if rules.needs_support(node):
        bar_class = "gantt-bar-blocked"
    elif is_readonly_ctx:
        bar_class = "gantt-bar-readonly"
    else:
        bar_class = f"gantt-bar-t{node.level}"

    return {
        "mode": "bar",
        "left_pct": f"{left_pct:.3f}%",
        "width_pct": f"{width_pct:.3f}%",
        "bar_class": bar_class,
        "high_priority": node.level == Level.TASK and node.priority in (Priority.URGENT, Priority.HIGH),
    }


@tag_login_required
@require_GET
def tree_view(request):
    user = request.user
    today = today_vn()
    year, month = _parse_month(request.GET.get("month"), today)
    month_start, month_end = month_bounds(year, month)
    total_days = (month_end - month_start).days + 1
    is_current_month = (year == today.year and month == today.month)

    search_q = (request.GET.get("q") or "").strip()
    can_archive_toggle = policy.can_view_archived_toggle(user)
    show_archived = can_archive_toggle and (request.GET.get("archived") == "1")

    visible_qs = policy.visible_nodes_queryset(user, include_archived=show_archived)
    all_visible = list(visible_qs)

    # Đếm vướng mắc trên các mục đang hoạt động (nhãn đỏ gọn theo B.3)
    active_support_count = sum(
        1 for n in all_visible if not n.is_in_archived_branch and rules.needs_support(n)
    )

    ordered = _build_tree_rows(all_visible, search_q)
    is_employee_only = user.role == Role.EMPLOYEE and not user.is_dept_head

    rows = []
    for node, depth, has_children in ordered:
        readonly_ctx = is_employee_only and node.level < Level.TASK
        rows.append(
            {
                "node": node,
                "depth": depth,
                "indent_px": depth * 18,
                "has_children": has_children,
                "is_overdue": rules.is_overdue(node, today),
                "needs_support": rules.needs_support(node),
                "is_archived_branch": node.is_in_archived_branch,
                "readonly_ctx": readonly_ctx,
                "timeline": _compute_timeline(node, month_start, month_end, total_days, readonly_ctx),
            }
        )

    days = []
    for offset in range(total_days):
        d = month_start + timedelta(days=offset)
        days.append(
            {
                "num": d.day,
                "is_weekend": d.weekday() >= 5,
                "is_today": is_current_month and d == today,
            }
        )

    context = {
        "active_tab": "tree",
        "rows": rows,
        "days": days,
        "total_days": total_days,
        "month_str": f"{year:04d}-{month:02d}",
        "month_label": f"Tháng {month}/{year}",
        "prev_month": _shift_month(year, month, -1),
        "next_month": _shift_month(year, month, 1),
        "current_month_str": f"{today.year:04d}-{today.month:02d}",
        "is_current_month": is_current_month,
        "search_q": search_q,
        "can_archive_toggle": can_archive_toggle,
        "show_archived": show_archived,
        "can_create": bool(policy.creatable_levels(user)),
        "active_support_count": active_support_count,
        "open_task_id": request.GET.get("task", ""),
        "open_task_tab": request.GET.get("tab", "comments"),
    }

    if is_htmx(request) and request.GET.get("partial") == "1":
        return render(request, "tree/_content.html", context)
    return render(request, "tree/page.html", context)
