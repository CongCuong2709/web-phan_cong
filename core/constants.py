"""Một nguồn hằng số và nhãn tiếng Việt 1-1 duy nhất cho toàn hệ thống TAG (Đặc tả 2.7)."""

from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Quản trị hệ thống"
    BOARD = "board", "Hội đồng quản trị"
    DIRECTOR = "director", "Điều hành"
    EMPLOYEE = "employee", "Nhân viên"


class Status(models.TextChoices):
    NOT_STARTED = "not_started", "Chưa bắt đầu"
    IN_PROGRESS = "in_progress", "Đang làm"
    PENDING_REVIEW = "pending_review", "Chờ duyệt"
    BLOCKED = "blocked", "Đang vướng"
    DONE = "done", "Đã xong"


class Priority(models.TextChoices):
    URGENT = "urgent", "Khẩn cấp"
    HIGH = "high", "Cao"
    NORMAL = "normal", "Bình thường"
    LOW = "low", "Thấp"


class Level(models.IntegerChoices):
    PROJECT = 1, "Dự án"
    PHASE = 2, "Giai đoạn"
    CATEGORY = 3, "Hạng mục"
    TASK = 4, "Đầu việc"


class CommentType(models.TextChoices):
    NOTE = "note", "Ghi chú"
    BLOCKER = "blocker", "Vướng mắc"
    START = "start", "Bắt đầu"
    SUBMIT = "submit", "Báo xong"
    COMPLETE = "complete", "Hoàn thành"
    REJECT = "reject", "Trả về làm lại"
    UNBLOCK = "unblock", "Gỡ vướng mắc"


class WeeklyStatus(models.TextChoices):
    DONE = "done", "Hoàn thành"
    IN_PROGRESS = "in_progress", "Đang làm"
    NOT_STARTED = "not_started", "Chưa bắt đầu"
    BLOCKED = "blocked", "Vướng mắc"


class NotificationKind(models.TextChoices):
    ASSIGNED = "assigned", "Giao việc"
    BLOCKER = "blocker", "Vướng mắc"
    SUBMITTED = "submitted", "Chờ duyệt"
    APPROVED = "approved", "Đã duyệt"
    REJECTED = "rejected", "Trả về"
    UNBLOCKED = "unblocked", "Gỡ vướng"
    COMMENT = "comment", "Trao đổi"


LEVEL_CODE_PREFIX = {
    Level.PROJECT: "DA",
    Level.PHASE: "GD",
    Level.CATEGORY: "HM",
    Level.TASK: "DV",
}

PRIORITY_ORDER = {
    Priority.URGENT: 1,
    Priority.HIGH: 2,
    Priority.NORMAL: 3,
    Priority.LOW: 4,
}

STATUS_SORT_ORDER = {
    Status.BLOCKED: 1,
    Status.PENDING_REVIEW: 2,
    Status.IN_PROGRESS: 3,
    Status.NOT_STARTED: 4,
    Status.DONE: 5,
}

# Bảng chuyển đổi trạng thái hợp lệ (Đặc tả 5.3)
ALLOWED_STATUS_TRANSITIONS = {
    Status.NOT_STARTED: {Status.IN_PROGRESS, Status.BLOCKED},
    Status.IN_PROGRESS: {Status.PENDING_REVIEW, Status.BLOCKED, Status.NOT_STARTED},
    Status.PENDING_REVIEW: {Status.DONE, Status.IN_PROGRESS},
    Status.BLOCKED: {Status.IN_PROGRESS, Status.NOT_STARTED},
    Status.DONE: set(),  # Vĩnh viễn — kể cả Quản trị hệ thống không đổi ngược
}

# 4 chuyển đổi cho phép của Người làm đầu việc T4 (Đặc tả 5.3)
ASSIGNEE_ALLOWED_TRANSITIONS = {
    (Status.NOT_STARTED, Status.IN_PROGRESS),
    (Status.IN_PROGRESS, Status.PENDING_REVIEW),
    (Status.IN_PROGRESS, Status.BLOCKED),
    (Status.BLOCKED, Status.NOT_STARTED),
}

STANDARD_DEPARTMENTS = [
    (1, "HDQT", "Hội đồng quản trị"),
    (2, "DH", "Ban Điều hành"),
    (3, "QLDA", "Ban Quản lý dự án"),
    (4, "KTTM", "Kế toán - Thu mua"),
    (5, "NS", "Nhân sự"),
    (6, "BCT", "Ban công trường"),
]
