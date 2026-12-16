from enum import StrEnum


class RequestCategory(StrEnum):
    """Phân loại yêu cầu xin phép (Domain Value Object)"""

    ABSENCE = "ABSENCE"  # Xin vắng sinh hoạt
    POSTPONE = "POSTPONE"  # Xin hoãn bài tập
    LATE = "LATE"  # Xin đi trễ
    OTHER = "OTHER"  # Khác
    CHANGE_MEETING = "CHANGE_MEETING"  # Xin đổi buổi sinh hoạt
    JOIN_MEETING = "JOIN_MEETING"  # Xin tham gia buổi sinh hoạt
