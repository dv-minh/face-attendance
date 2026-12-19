"""Sinh viên: xem kết quả và ảnh từng buổi (FR-13), gửi khiếu nại khi bị báo vắng (FR-14)."""

import streamlit as st

from core.db.models import Student
from core.services import ServiceError, attendance, claims, classes
from ui.components import (
    attendance_lists,
    db_session,
    photo_with_faces,
    select_class,
    select_student,
    session_counts,
    stored_image,
)

NO_FACE = 0  # lựa chọn "không thấy mặt mình được đánh số"
PREVIEW_WIDTH = 120


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _choose_session(class_id: int, student: Student | None) -> int | None:
    with db_session() as db:
        sessions = attendance.list_sessions(db, class_id)
        history = attendance.student_history(db, student.id) if student else []
    if not sessions:
        st.info("Lớp chưa có buổi nào được điểm danh.")
        return None
    dates = {session.id: session.session_date for session in sessions}
    status_by_date = {row.session_date: row.status for row in history}

    def label(session_id: int) -> str:
        day = dates[session_id]
        status = status_by_date.get(day)
        return f"{day:%d/%m/%Y}" + (f" · {attendance.STATUS_LABELS[status]}" if status else "")

    return st.selectbox("Buổi học", options=list(dates), format_func=label)


def _claims_history(items: list[claims.StudentClaim]) -> None:
    for item in items:
        target = f"mặt số {item.face_no}" if item.face_no else "chỉ có ghi chú"
        text = (
            f"Khiếu nại lúc {item.created_at:%H:%M %d/%m/%Y} ({target}): "
            f"**{claims.STATUS_LABELS[item.status]}**"
        )
        if item.reason:
            text += f". Lý do: {item.reason}"
        st.markdown(text)


def _claim_form(session_id: int, student: Student) -> None:
    with db_session() as db:
        faces = claims.list_unknown_faces(db, session_id)
    by_id = {face.face_id: face for face in faces}
    st.caption(
        "Chạm vào khung quanh mặt bạn trên ảnh để xem số, rồi chọn số đó bên dưới. "
        "Không thấy mặt mình được đánh số thì chọn dòng cuối và ghi chú."
    )
    face_id = st.selectbox(
        "Mặt của bạn",
        options=[*by_id, NO_FACE],
        format_func=lambda fid: (
            f"Mặt số {by_id[fid].face_no}" if fid in by_id else "Không thấy mặt mình được đánh số"
        ),
        key=f"claim_face_{session_id}_{student.id}",
    )
    if face_id in by_id:
        st.image(stored_image(by_id[face_id].crop_key), width=PREVIEW_WIDTH)
    with st.form(f"claim_{session_id}_{student.id}", clear_on_submit=True):
        note = st.text_area(
            "Ghi chú" + (" (không bắt buộc)" if face_id in by_id else ""),
            placeholder="Ví dụ: em ngồi bàn cuối, bị bạn phía trước che mặt.",
        )
        if st.form_submit_button("Gửi khiếu nại", type="primary"):
            try:
                with db_session() as db:
                    claims.submit_claim(
                        db, session_id, student.id, face_id if face_id in by_id else None, note
                    )
            except ServiceError as error:
                st.error(str(error))
            else:
                _flash("Đã gửi khiếu nại, đang chờ admin duyệt.")
                st.rerun()


def _claim_section(result: attendance.SessionResult, student: Student) -> None:
    st.subheader("Khiếu nại")
    current = next(s for s in result.present + result.absent if s.student_id == student.id)
    st.write(
        f"Bạn được tính: **{attendance.STATUS_LABELS[current.status]}** "
        f"(nguồn: {attendance.SOURCE_LABELS[current.source]})"
    )
    with db_session() as db:
        history = claims.list_student_claims(db, result.session_id, student.id)
    _claims_history(history)
    if current.status == "present":
        return
    if any(item.status == "pending" for item in history):
        st.info("Khiếu nại của bạn đang chờ admin duyệt.")
        return
    _claim_form(result.session_id, student)


def sessions_page() -> None:
    st.title("Kết quả điểm danh")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with st.columns([2, 1])[0]:
        with db_session() as db:
            class_ = select_class(db)
            if class_ is None:
                return
            # Dùng chung key với trang Thông tin cá nhân để không phải chọn lại tên.
            student = select_student(
                classes.list_students(db, class_.id),
                label="Bạn là ai? (chọn để gửi khiếu nại)",
                key=f"profile_student_{class_.id}",
            )
        session_id = _choose_session(class_.id, student)
    if session_id is None:
        return

    with db_session() as db:
        result = attendance.get_session_result(db, session_id)
    session_counts(result)
    photos_column, side_column = st.columns([2, 1], gap="large")
    with photos_column:
        if not result.photos:
            st.info("Buổi này không còn ảnh nào.")
        for index, photo in enumerate(result.photos, start=1):
            st.markdown(f"**Ảnh {index}** · {len(photo.faces)} mặt")
            photo_with_faces(photo)
        st.caption("Khung xanh: đã nhận ra · khung cam: chưa xác định. Chạm vào khung để xem số.")
    with side_column:
        if student is not None:
            _claim_section(result, student)
        attendance_lists(result, height=400)


sessions_page()
