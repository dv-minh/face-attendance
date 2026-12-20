"""Sinh viên: xem kết quả và ảnh từng buổi (FR-13), gửi khiếu nại khi bị báo vắng (FR-14)."""

import streamlit as st

from core.services import ServiceError, attendance, claims
from ui.components import (
    attendance_lists,
    db_session,
    photo_gallery,
    select_class,
    session_counts,
    stored_image,
)

NO_FACE = 0  # lựa chọn "không thấy mặt mình được đánh số"
FACE_WIDTH = 90  # ảnh từng mặt chưa xác định trong hộp khiếu nại


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _choose_session(class_id: int) -> int | None:
    with db_session() as db:
        sessions = attendance.list_sessions(db, class_id)
    if not sessions:
        st.info("Lớp chưa có buổi nào được điểm danh.")
        return None
    dates = {session.id: session.session_date for session in sessions}
    return st.selectbox(
        "Buổi học", options=list(dates), format_func=lambda sid: f"{dates[sid]:%d/%m/%Y}"
    )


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


def _claim_form(session_id: int, student_id: int, faces: list[claims.UnknownFace]) -> None:
    by_no = {face.face_no: face for face in faces}
    face_no = st.selectbox(
        "Mặt của bạn",
        options=[*by_no, NO_FACE],
        format_func=lambda no: (
            f"Mặt số {no}" if no in by_no else "Không thấy mặt mình được đánh số"
        ),
        index=None,
        placeholder="Chọn số của mặt bạn ở trên",
        key=f"claim_face_{session_id}_{student_id}",
    )
    face = by_no.get(face_no) if face_no is not None else None
    with st.form(f"claim_{session_id}_{student_id}", clear_on_submit=True, border=False):
        note = st.text_area(
            "Ghi chú" + (" (không bắt buộc)" if face else ""),
            placeholder="Ví dụ: em ngồi bàn cuối, bị bạn phía trước che mặt.",
        )
        if st.form_submit_button("Gửi khiếu nại", type="primary"):
            if face_no is None:
                st.error("Hãy chọn số mặt của bạn, hoặc “Không thấy mặt mình được đánh số”.")
                return
            try:
                with db_session() as db:
                    claims.submit_claim(
                        db, session_id, student_id, face.face_id if face else None, note
                    )
            except ServiceError as error:
                st.error(str(error))
            else:
                _flash("Đã gửi khiếu nại, đang chờ admin duyệt.")
                st.rerun()


def _claim_dialog(result: attendance.SessionResult, class_id: int) -> None:
    """Xem các mặt chưa xác định, chọn tên trong danh sách vắng, chọn mặt rồi gửi (FR-14)."""
    with db_session() as db:
        faces = claims.list_unknown_faces(db, result.session_id)
    if faces:
        st.caption("Các mặt chưa xác định trong ảnh của buổi. Tìm mặt bạn rồi nhớ số bên dưới ảnh.")
        st.image(
            [stored_image(face.crop_key) for face in faces],
            caption=[f"Số {face.face_no}" for face in faces],
            width=FACE_WIDTH,
        )
    by_id = {item.student_id: item for item in result.absent}
    # Đã chọn tên ở trang Thông tin cá nhân và đang vắng thì chọn sẵn.
    remembered = st.session_state.get(f"profile_student_{class_id}")
    student_id = st.selectbox(
        "Bạn là ai? (chọn trong danh sách vắng)",
        options=list(by_id),
        format_func=lambda sid: by_id[sid].label,
        index=list(by_id).index(remembered) if remembered in by_id else None,
        placeholder="Gõ mã số hoặc tên để tìm",
    )
    if student_id is None:
        return
    with db_session() as db:
        history = claims.list_student_claims(db, result.session_id, student_id)
    _claims_history(history)
    if any(item.status == "pending" for item in history):
        st.info("Khiếu nại của bạn đang chờ admin duyệt.")
        return
    _claim_form(result.session_id, student_id, faces)


def _open_claim_dialog(result: attendance.SessionResult, class_id: int) -> None:
    # Ngày buổi học nằm ngay trên tiêu đề hộp thoại nên tiêu đề được tạo theo từng buổi.
    title = f"Khiếu nại vắng nhầm · buổi {result.session_date:%d/%m/%Y}"
    st.dialog(title, width="large")(_claim_dialog)(result, class_id)


def sessions_page() -> None:
    st.title("Kết quả điểm danh")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with st.columns([2, 1])[0]:
        with db_session() as db:
            class_ = select_class(db)
        if class_ is None:
            return
        session_id = _choose_session(class_.id)
    if session_id is None:
        return

    with db_session() as db:
        result = attendance.get_session_result(db, session_id)
    with st.container(horizontal=True, vertical_alignment="center"):
        session_counts(result)
        if result.absent and st.button("Khiếu nại vắng nhầm", icon=":material/report:"):
            _open_claim_dialog(result, class_.id)
    photos_column, lists_column = st.columns([2, 1], gap="large")
    with photos_column:
        photo_gallery(result.photos)
    with lists_column:
        attendance_lists(result)


sessions_page()
