"""Tầng nghiệp vụ: nhận Session SQLAlchemy (và engine nhận diện) qua tham số.

Không import Streamlit để test được và dùng lại được nếu đổi giao diện.
"""


class ServiceError(Exception):
    """Lỗi nghiệp vụ có thông điệp tiếng Việt để giao diện hiện thẳng cho người dùng."""
