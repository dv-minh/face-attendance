"""Admin: điểm danh một buổi, upload thêm, xóa ảnh, sửa tay (FR-09 → FR-12, FR-18)."""

from dataclasses import dataclass
from datetime import date

import numpy as np
import streamlit as st

from core.services import ServiceError, attendance, classes
from ui.components import (
    attendance_lists,
    class_label,
    db_session,
    get_face_engine,
    photo_with_faces,
    select_class,
    select_student,
    session_counts,
)

NEW_SESSION = 0
_SESSION_KEY = "attendance_session_choice"
_BUSY_KEY = "attendance_busy"
_UPLOADER_KEY = "attendance_uploader_round"
_VIEW_KEY = "attendance_view"
VIEWS = ["Kết quả", "Thêm ảnh", "Sửa tay"]


@dataclass(frozen=True)
class PendingPhoto:
    name: str
    data: bytes
    thumbnail: np.ndarray


@st.cache_data(show_spinner=False, max_entries=100)
def _thumbnail(file_id: str, _data: bytes) -> np.ndarray:
    # Cache theo file_id của Streamlit: tránh băm vài MB mỗi lần trang chạy lại.
    return attendance.make_thumbnail(_data)


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _set_busy() -> None:
    st.session_state[_BUSY_KEY] = True


def _show_thumbnails(photos: list[PendingPhoto], columns: int = 3) -> None:
    grid = st.columns(columns)
    for index, photo in enumerate(photos):
        grid[index % columns].image(photo.thumbnail, caption=f"Ảnh {index + 1}")


@st.dialog("Xác nhận xử lý", width="large", dismissible=False)
def _confirm_process(
    class_id: int, class_name: str, session_date: date, photos: list[PendingPhoto]
) -> None:
    """Chưa ghi gì cho tới khi bấm "Xác nhận" (FR-09); nút bị khóa trong lúc xử lý."""
    busy = bool(st.session_state.get(_BUSY_KEY))
    st.markdown(
        f"- Lớp: **{class_name}**\n"
        f"- Ngày buổi học: **{session_date:%d/%m/%Y}**\n"
        f"- Số ảnh: **{len(photos)}**"
    )
    _show_thumbnails(photos, columns=4)

    left, right = st.columns(2)
    left.button("Xác nhận", type="primary", width="stretch", disabled=busy, on_click=_set_busy)
    if right.button("Hủy", width="stretch", disabled=busy):
        st.rerun()
    if not busy:
        return

    progress = st.progress(0.0, text="Đang chuẩn bị model nhận diện...")
    try:
        engine = get_face_engine()

        def on_progress(done: int, total: int) -> None:
            progress.progress(done / total, text=f"Đã xử lý {done}/{total} ảnh")

        with db_session() as db:
            session = attendance.add_photos(
                db, engine, class_id, session_date, [p.data for p in photos], on_progress
            )
    except ServiceError as error:
        st.error(str(error))
        return
    finally:
        st.session_state[_BUSY_KEY] = False

    st.session_state[_SESSION_KEY] = session.id
    st.session_state[_VIEW_KEY] = VIEWS[0]
    st.session_state[_UPLOADER_KEY] = st.session_state.get(_UPLOADER_KEY, 0) + 1
    _flash(f"Đã xử lý {len(photos)} ảnh cho buổi {session_date:%d/%m/%Y}.")
    st.rerun()


@st.dialog("Xóa ảnh")
def _confirm_delete_photo(photo_id: int, photo_name: str) -> None:
    st.write(
        f"Xóa **{photo_name}** khỏi buổi? Kết quả tự động được tính lại từ các ảnh còn lại; "
        "trạng thái đã sửa tay giữ nguyên."
    )
    left, right = st.columns(2)
    if left.button("Xóa ảnh", type="primary", width="stretch"):
        try:
            with db_session() as db:
                attendance.delete_photo(db, photo_id)
        except ServiceError as error:
            st.error(str(error))
            return
        _flash(f"Đã xóa {photo_name} và tính lại kết quả.")
        st.rerun()
    if right.button("Hủy", width="stretch"):
        st.rerun()


def _choose_session(class_id: int) -> tuple[int | None, date]:
    """Chọn buổi đã có hoặc tạo buổi mới theo ngày; mặc định là buổi hôm nay."""
    with db_session() as db:
        sessions = attendance.list_sessions(db, class_id)
    dates = {session.id: session.session_date for session in sessions}
    today_id = next((sid for sid, day in dates.items() if day == date.today()), NEW_SESSION)
    if st.session_state.get(_SESSION_KEY) not in [NEW_SESSION, *dates]:
        st.session_state[_SESSION_KEY] = today_id
    st.session_state.setdefault(_VIEW_KEY, VIEWS[0])

    choice = st.selectbox(
        "Buổi học",
        options=[NEW_SESSION, *dates],
        format_func=lambda sid: "➕ Buổi mới" if sid == NEW_SESSION else f"{dates[sid]:%d/%m/%Y}",
        key=_SESSION_KEY,
    )
    if choice != NEW_SESSION:
        return choice, dates[choice]

    session_date = st.date_input("Ngày buổi học", value=date.today(), format="DD/MM/YYYY")
    existing = next((sid for sid, day in dates.items() if day == session_date), None)
    if existing is not None:
        st.info("Ngày này đã có buổi học; ảnh mới sẽ được gộp vào buổi đó.")
    return existing, session_date


def _upload_section(class_id: int, class_name: str, session_date: date) -> None:
    round_no = st.session_state.get(_UPLOADER_KEY, 0)
    files = st.file_uploader(
        "Chọn ảnh lớp",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
        key=f"attendance_uploader_{round_no}",
    )
    st.caption("Trên điện thoại, bấm nút chọn file để chụp trực tiếp hoặc lấy ảnh từ thư viện.")
    if not files:
        return

    selected: list[PendingPhoto] = []
    grid = st.columns(3)
    for index, file in enumerate(files):
        column = grid[index % 3]
        data = file.getvalue()
        try:
            thumbnail = _thumbnail(file.file_id, data)
        except ServiceError:
            column.warning(f"Không đọc được {file.name}, ảnh này sẽ bị bỏ qua.")
            continue
        column.image(thumbnail, caption=file.name)
        if column.checkbox("Dùng ảnh này", value=True, key=f"use_{round_no}_{file.file_id}"):
            selected.append(PendingPhoto(file.name, data, thumbnail))

    busy = bool(st.session_state.get(_BUSY_KEY))
    label = f"Xử lý {len(selected)} ảnh" if selected else "Xử lý"
    if st.button(label, type="primary", disabled=not selected or busy):
        _confirm_process(class_id, class_name, session_date, selected)


def _results_section(result: attendance.SessionResult) -> None:
    session_counts(result)
    # Ảnh bên trái, danh sách bên phải; trên điện thoại hai cột xếp chồng, ảnh ở trên.
    photos_column, lists_column = st.columns([2, 1], gap="large")
    with photos_column:
        if not result.photos:
            st.info("Buổi này không còn ảnh nào.")
        for index, photo in enumerate(result.photos, start=1):
            name = f"Ảnh {index}"
            header, action = st.columns([4, 1], vertical_alignment="center")
            header.markdown(
                f"**{name}** · {len(photo.faces)} mặt · tải lên {photo.uploaded_at:%H:%M}"
            )
            if action.button("🗑️ Xóa", key=f"delete_photo_{photo.photo_id}"):
                _confirm_delete_photo(photo.photo_id, name)
            photo_with_faces(photo)
        st.caption("Khung xanh: đã nhận ra · khung cam: chưa xác định. Chạm vào khung để xem tên.")
    with lists_column:
        attendance_lists(result)


def _manual_section(class_id: int, result: attendance.SessionResult) -> None:
    with db_session() as db:
        students = classes.list_students(db, class_id)
    student = select_student(students, key=f"manual_student_{result.session_id}")
    if student is None:
        return
    current = next(s for s in result.present + result.absent if s.student_id == student.id)
    st.write(
        f"Hiện tại: **{attendance.STATUS_LABELS[current.status]}** "
        f"(nguồn: {attendance.SOURCE_LABELS[current.source]})"
    )
    with st.form(f"manual_{result.session_id}_{student.id}", clear_on_submit=True):
        status = st.radio(
            "Trạng thái mới",
            options=list(attendance.STATUS_LABELS),
            format_func=lambda value: attendance.STATUS_LABELS[value],
            index=0 if current.status == "absent" else 1,
            horizontal=True,
        )
        reason = st.text_input("Lý do (không bắt buộc)")
        if st.form_submit_button("Lưu", type="primary"):
            try:
                with db_session() as db:
                    attendance.set_manual_status(db, result.session_id, student.id, status, reason)
            except ServiceError as error:
                st.error(str(error))
            else:
                _flash(f"Đã sửa {current.label} thành {attendance.STATUS_LABELS[status]}.")
                st.rerun()


def take_attendance_page() -> None:
    st.title("Điểm danh")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    class_column, session_column, _ = st.columns([2, 1, 1])
    with class_column, db_session() as db:
        class_ = select_class(db)
    if class_ is None:
        st.page_link("ui/pages/classes.py", label="Tạo lớp trước", icon="🏫")
        return
    with session_column:
        session_id, session_date = _choose_session(class_.id)

    if session_id is None:
        with st.columns([2, 1])[0]:
            _upload_section(class_.id, class_label(class_), session_date)
        return

    with db_session() as db:
        result = attendance.get_session_result(db, session_id)
    # segmented_control giữ lựa chọn qua các lần chạy lại; st.tabs sẽ nhảy về tab đầu.
    view = st.segmented_control("Mục", options=VIEWS, key=_VIEW_KEY, label_visibility="collapsed")
    if view == "Thêm ảnh":
        with st.columns([2, 1])[0]:
            st.caption("Kết quả của ảnh mới được gộp với các ảnh trước của buổi.")
            _upload_section(class_.id, class_label(class_), session_date)
    elif view == "Sửa tay":
        with st.columns([2, 1])[0]:
            st.caption("Trạng thái sửa tay không bị ghi đè khi xóa ảnh hay thêm ảnh.")
            _manual_section(class_.id, result)
    else:
        _results_section(result)


take_attendance_page()
