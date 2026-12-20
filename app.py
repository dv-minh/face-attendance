"""Điểm vào của app: cấu hình trang, khởi tạo CSDL, điều hướng theo trạng thái đăng nhập."""

import streamlit as st

from core.db.session import init_db
from ui.auth import is_admin, login_page, logout_page
from ui.styles import inject_styles


@st.cache_resource
def _prepare_database() -> None:
    init_db()


def home_page() -> None:
    st.title("Điểm danh khuôn mặt")
    st.write(
        "Sinh viên chọn lớp và tên mình để xem ảnh mẫu, kết quả từng buổi "
        "và gửi khiếu nại khi bị báo vắng nhầm."
    )
    if is_admin():
        st.success("Bạn đang đăng nhập với quyền quản trị.")


def main() -> None:
    st.set_page_config(page_title="Điểm danh khuôn mặt", page_icon="📸", layout="wide")
    inject_styles()
    _prepare_database()

    home = st.Page(home_page, title="Trang chủ", icon="🏠", default=True)

    def logout() -> None:
        logout_page(home)

    profile = st.Page("ui/pages/profile.py", title="Thông tin cá nhân", icon="🙋")
    sessions = st.Page("ui/pages/sessions.py", title="Kết quả điểm danh", icon="📋")
    if is_admin():
        pages = {
            "": [home, sessions, profile],
            "Quản trị": [
                st.Page("ui/pages/take_attendance.py", title="Điểm danh", icon="📸"),
                st.Page("ui/pages/classes.py", title="Lớp và sinh viên", icon="🏫"),
                st.Page("ui/pages/templates.py", title="Ảnh mẫu", icon="🖼️"),
                st.Page("ui/pages/claims.py", title="Khiếu nại", icon="📨"),
                st.Page(logout, title="Đăng xuất", icon="🚪", url_path="logout"),
            ],
        }
    else:
        pages = {
            "": [
                home,
                sessions,
                profile,
                st.Page(login_page, title="Đăng nhập admin", icon="🔐", url_path="login"),
            ],
        }
    st.navigation(pages).run()


main()
