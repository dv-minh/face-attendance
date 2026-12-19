"""Đăng nhập admin: tài khoản trong .streamlit/secrets.toml, trạng thái trong st.session_state."""

import hmac

import streamlit as st

_ADMIN_KEY = "is_admin"


def is_admin() -> bool:
    return bool(st.session_state.get(_ADMIN_KEY, False))


def _admin_credentials() -> tuple[str, str] | None:
    try:
        admin = st.secrets["admin"]
        return str(admin["username"]), str(admin["password"])
    except (FileNotFoundError, KeyError):
        return None


def _matches(given: str, expected: str) -> bool:
    return hmac.compare_digest(given.encode("utf-8"), expected.encode("utf-8"))


def login_page() -> None:
    st.title("Đăng nhập quản trị")
    credentials = _admin_credentials()
    if credentials is None:
        st.error("Chưa cấu hình tài khoản admin trong .streamlit/secrets.toml (xem README).")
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


def logout_page() -> None:
    st.session_state[_ADMIN_KEY] = False
    st.rerun()
