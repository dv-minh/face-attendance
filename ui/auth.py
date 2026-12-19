"""Đăng nhập admin: tài khoản trong .env (qua core.config), trạng thái trong st.session_state."""

import hmac

import streamlit as st

from core import config

_ADMIN_KEY = "is_admin"


def is_admin() -> bool:
    return bool(st.session_state.get(_ADMIN_KEY, False))


def _admin_credentials() -> tuple[str, str] | None:
    if not config.ADMIN_USERNAME or not config.ADMIN_PASSWORD:
        return None
    return config.ADMIN_USERNAME, config.ADMIN_PASSWORD


def _matches(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode("utf-8"), expected.encode("utf-8"))


def login_page() -> None:
    st.title("Đăng nhập quản trị")
    credentials = _admin_credentials()
    if credentials is None:
        st.error("Chưa cấu hình ADMIN_USERNAME và ADMIN_PASSWORD trong file .env (xem README).")
        return

    with st.form("login"):
        username = st.text_input("Tên đăng nhập")
        password = st.text_input("Mật khẩu", type="password")
        submitted = st.form_submit_button("Đăng nhập", type="primary")

    if submitted:
        expected_username, expected_password = credentials
        # Luôn so cả hai để thời gian phản hồi không lộ tên đăng nhập đúng hay sai.
        username_ok = _matches(username, expected_username)
        password_ok = _matches(password, expected_password)
        if username_ok and password_ok:
            st.session_state[_ADMIN_KEY] = True
            st.rerun()
        st.error("Sai tên đăng nhập hoặc mật khẩu.")


@st.dialog("Đăng xuất", dismissible=False)
def _confirm_logout(home: st.Page) -> None:
    st.write("Bạn muốn đăng xuất khỏi tài khoản quản trị?")
    left, right = st.columns(2)
    if left.button("Đăng xuất", type="primary", width="stretch"):
        st.session_state[_ADMIN_KEY] = False
        st.rerun()
    if right.button("Hủy", width="stretch"):
        st.switch_page(home)


def logout_page(home: st.Page) -> None:
    """Trang "Đăng xuất" chỉ mở hộp xác nhận; bấm Hủy thì quay về `home`."""
    _confirm_logout(home)
