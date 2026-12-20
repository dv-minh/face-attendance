"""CSS chung của app, nạp một lần trong `app.py` (Streamlit chưa có tùy chọn thay cho việc này)."""

import streamlit as st

# Tiền tố key của các widget trong thẻ ảnh; Streamlit gắn class `st-key-<key>` để CSS nhắm tới.
THUMB_KEY = "thumb_"
ZOOM_KEY = "zoom_"
TRASH_KEY = "trash_"
# Thẻ mặt bấm được ở trang Ảnh mẫu: `pick_` là ảnh, `picked_` là ảnh đang được chọn.
PICK_KEY = "pick_"
PICKED_KEY = "picked_"

_CSS = f"""
/* Hộp thoại căn giữa màn hình. margin auto trong flex: cao hơn màn hình thì tự về sát đầu
   và cuộn, không bị cắt mất phần tiêu đề như khi dùng align-items: center. */
[data-testid="stDialog"] {{ padding: 16px; box-sizing: border-box; }}
[data-testid="stDialog"] > div {{ margin: auto !important; }}

/* Ảnh bấm được: ảnh nằm trong container có key, st.button phủ kín ảnh (trong suốt, chỉ hiện
   biểu tượng khi rê chuột). Dùng cho thẻ ảnh của buổi (zoom_) và thẻ mặt ở trang Ảnh mẫu
   (pick_). */
[class*="st-key-{THUMB_KEY}"],
[class*="st-key-{PICK_KEY}"],
[class*="st-key-{PICKED_KEY}"] {{
    position: relative;
    border-radius: 0.5rem;
    overflow: hidden;
}}
[class*="st-key-{PICKED_KEY}"]::after {{
    content: "";
    position: absolute;
    inset: 0;
    z-index: 3;
    border: 4px solid #1565c0;
    border-radius: 0.5rem;
    pointer-events: none;
}}
[class*="st-key-{ZOOM_KEY}"],
[class*="st-key-{PICK_KEY}"] [data-testid="stElementContainer"]:has(> [data-testid="stButton"]),
[class*="st-key-{PICKED_KEY}"] [data-testid="stElementContainer"]:has(> [data-testid="stButton"]) {{
    position: absolute;
    inset: 0;
    z-index: 1;
    width: 100% !important;
    height: 100% !important;
}}
[class*="st-key-{ZOOM_KEY}"] [data-testid="stButton"],
[class*="st-key-{ZOOM_KEY}"] button,
[class*="st-key-{PICK_KEY}"] [data-testid="stButton"],
[class*="st-key-{PICK_KEY}"] button,
[class*="st-key-{PICKED_KEY}"] [data-testid="stButton"],
[class*="st-key-{PICKED_KEY}"] button {{
    width: 100%;
    height: 100%;
}}
[class*="st-key-{ZOOM_KEY}"] button,
[class*="st-key-{PICK_KEY}"] button,
[class*="st-key-{PICKED_KEY}"] button {{
    background: transparent;
    border: 0;
    border-radius: 0;
    color: transparent;
    font-size: 2rem;
    transition: background 0.15s, color 0.15s;
}}
[class*="st-key-{ZOOM_KEY}"] button:hover,
[class*="st-key-{ZOOM_KEY}"] button:focus-visible,
[class*="st-key-{PICK_KEY}"] button:hover,
[class*="st-key-{PICK_KEY}"] button:focus-visible,
[class*="st-key-{PICKED_KEY}"] button:hover {{
    background: rgba(0, 0, 0, 0.3);
    color: #fff;
}}
[class*="st-key-{ZOOM_KEY}"] button p,
[class*="st-key-{ZOOM_KEY}"] button span,
[class*="st-key-{PICK_KEY}"] button p,
[class*="st-key-{PICK_KEY}"] button span,
[class*="st-key-{PICKED_KEY}"] button p,
[class*="st-key-{PICKED_KEY}"] button span {{
    color: inherit;
}}
[class*="st-key-{ZOOM_KEY}"] button [role="img"],
[class*="st-key-{PICK_KEY}"] button [role="img"],
[class*="st-key-{PICKED_KEY}"] button [role="img"] {{
    font-size: 2.2rem !important;
    width: 2.2rem !important;
    height: 2.2rem !important;
}}

/* Thùng rác ở góc phải trên của ảnh: nền trong suốt, icon trắng; rê vào ảnh thì icon đỏ để
   biết đây là nút xóa. */
[class*="st-key-{TRASH_KEY}"] {{
    position: absolute;
    top: 4px;
    right: 4px;
    z-index: 2;
    width: auto;
}}
[class*="st-key-{TRASH_KEY}"] button {{
    width: 32px;
    min-height: 0;
    height: 32px;
    padding: 0;
    border: 0;
    border-radius: 50%;
    background: transparent;
    color: #fff;
    filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.7));
    transition: color 0.15s, transform 0.15s;
}}
[class*="st-key-{THUMB_KEY}"]:hover [class*="st-key-{TRASH_KEY}"] button {{
    color: #ff4d4f;
}}
[class*="st-key-{TRASH_KEY}"] button:hover {{
    background: transparent;
    color: #ff1f24;
    transform: scale(1.2);
}}
"""


def inject_styles() -> None:
    st.html(f"<style>{_CSS}</style>")
