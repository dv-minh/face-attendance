"""Sinh viên: xem 3 ô ảnh mẫu, lịch sử điểm danh, gửi yêu cầu thay ảnh (FR-06, FR-07)."""

import streamlit as st

from core import config
from core.db.models import Student
from core.services import ServiceError, attendance, classes, templates
from ui.components import (
    db_session,
    get_face_engine,
    select_class,
    select_student,
    stored_image,
    table_height,
)

_UPLOADER_KEY = "profile_uploader_round"
SLOT_IMAGE_WIDTH = 140


def _slots_section(slots: list[templates.SlotView]) -> None:
    st.subheader("Ảnh mẫu")
    columns = st.columns(config.TEMPLATE_SLOTS)
    for column, slot in zip(columns, slots, strict=True):
        with column:
            st.markdown(f"**Ô {slot.slot}**")
            if slot.image_key:
                st.image(stored_image(slot.image_key), width=SLOT_IMAGE_WIDTH)
            else:
                st.caption("chưa có")
            if slot.has_pending_request:
                st.caption("⏳ Đang chờ duyệt ảnh mới")


def _history_section(history: list[attendance.HistoryRow]) -> None:
    present = sum(row.status == "present" for row in history)
    st.subheader("Lịch sử điểm danh")
    if not history:
        st.caption("Lớp chưa có buổi nào.")
        return
    st.write(f"Có mặt **{present}/{len(history)}** buổi.")
    rows = [
        {
            "Ngày": f"{row.session_date:%d/%m/%Y}",
            "Trạng thái": attendance.STATUS_LABELS[row.status],
            "Nguồn": attendance.SOURCE_LABELS[row.source],
        }
        for row in history
    ]
    st.dataframe(rows, hide_index=True, width="stretch", height=table_height(len(rows)))


def _request_section(student: Student) -> None:
    st.subheader("Gửi ảnh mẫu mới")
    st.caption(
        "Chụp rõ mặt, nhìn thẳng, chỉ một mình bạn trong ảnh. "
        "Ảnh sẽ chờ admin duyệt; gửi lại cho cùng ô sẽ thay ảnh đang chờ."
    )
    round_no = st.session_state.get(_UPLOADER_KEY, 0)
    slot = st.radio(
        "Ô muốn lấp hoặc thay",
        options=list(range(1, config.TEMPLATE_SLOTS + 1)),
        format_func=lambda n: f"Ô {n}",
        horizontal=True,
        key=f"profile_slot_{student.id}",
    )
    file = st.file_uploader(
        "Ảnh của bạn",
        type=["jpg", "jpeg", "png", "webp"],
        key=f"profile_upload_{student.id}_{round_no}",
    )
    if st.button("Gửi yêu cầu", type="primary", disabled=file is None):
        assert file is not None
        try:
            with st.spinner("Đang kiểm tra ảnh..."), db_session() as db:
                templates.submit_request(db, get_face_engine(), student.id, slot, file.getvalue())
        except ServiceError as error:
            st.error(str(error))
            return
        st.session_state[_UPLOADER_KEY] = round_no + 1
        st.session_state["flash"] = f"Đã gửi ảnh cho ô {slot}, đang chờ admin duyệt."
        st.rerun()


def profile_page() -> None:
    st.title("Thông tin cá nhân")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with st.columns([2, 1])[0], db_session() as db:
        class_ = select_class(db)
        if class_ is None:
            return
        student = select_student(
            classes.list_students(db, class_.id),
            label="Bạn là ai?",
            key=f"profile_student_{class_.id}",
        )
    if student is None:
        return

    with db_session() as db:
        slots = templates.get_student_slots(db, student.id)
        history = attendance.student_history(db, student.id)

    main_column, side_column = st.columns([2, 1], gap="large")
    with main_column:
        _slots_section(slots)
        _history_section(history)
    with side_column:
        _request_section(student)


profile_page()
