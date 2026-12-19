"""Điểm vào của app: cấu hình trang, khởi tạo CSDL, điều hướng theo trạng thái đăng nhập."""

import streamlit as st

from core.db.session import init_db
from ui.auth import is_admin, login_page, logout_page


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
    st.set_page_config(page_title="Điểm danh khuôn mặt", page_icon="📸")
    _prepare_database()

    home = st.Page(home_page, title="Trang chủ", icon="🏠", default=True)
    if is_admin():
        pages = {
            "": [home],
            "Quản trị": [st.Page(logout_page, title="Đăng xuất", icon="🚪", url_path="logout")],
        }
    else:
        pages = {
            "": [home, st.Page(login_page, title="Đăng nhập admin", icon="🔐", url_path="login")],
        }
    st.navigation(pages).run()


main()
