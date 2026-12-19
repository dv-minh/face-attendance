"""Admin: tạo, sửa lớp; thêm, sửa, xóa sinh viên (FR-02, FR-03).

Danh sách sinh viên mỗi dòng có nút sửa và xóa; thao tác ghi dữ liệu mở hộp thoại riêng.
"""

import streamlit as st

from core.db.models import Student
from core.services import ServiceError, classes
from ui.components import db_session, select_class

CODE_WIDTH = 110  # cột mã số trong mỗi dòng sinh viên
LIST_HEIGHT = 520  # khung danh sách tự cuộn: lớp 80 người không đẩy trang quá dài
_ADD_ROUND_KEY = "add_student_round"  # đổi key form để làm trống ô nhập sau khi thêm
_ADDED_KEY = "add_student_added"  # thông báo trong hộp thoại khi "Thêm và nhập tiếp"


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _class_fields(name: str = "", course_code: str = "", semester: str = "") -> tuple[str, ...]:
    new_name = st.text_input("Tên lớp", value=name, placeholder="Ví dụ: Thị giác máy tính")
    new_code = st.text_input("Mã học phần", value=course_code, placeholder="Ví dụ: CS401")
    new_semester = st.text_input("Học kỳ", value=semester, placeholder="Ví dụ: HK1 2026-2027")
    return new_name, new_code, new_semester


def _dialog_buttons(submit_label: str) -> tuple[bool, bool]:
    left, right = st.columns(2)
    submitted = left.form_submit_button(submit_label, type="primary", width="stretch")
    cancelled = right.form_submit_button("Hủy", width="stretch")
    return submitted, cancelled


@st.dialog("Tạo lớp mới")
def _create_class_dialog() -> None:
    with st.form("create_class"):
        name, course_code, semester = _class_fields()
        submitted, cancelled = _dialog_buttons("Tạo lớp")
    if cancelled:
        st.rerun()
    if not submitted:
        return
    try:
        with db_session() as db:
            class_ = classes.create_class(db, name, course_code, semester)
    except ServiceError as error:
        st.error(str(error))
        return
    st.session_state["class_id"] = class_.id
    _flash(f"Đã tạo lớp {class_.name}.")
    st.rerun()


@st.dialog("Sửa thông tin lớp")
def _edit_class_dialog(class_id: int, name: str, course_code: str, semester: str) -> None:
    with st.form(f"edit_class_{class_id}"):
        new_name, new_code, new_semester = _class_fields(name, course_code, semester)
        submitted, cancelled = _dialog_buttons("Lưu")
    if cancelled:
        st.rerun()
    if not submitted:
        return
    try:
        with db_session() as db:
            classes.update_class(db, class_id, new_name, new_code, new_semester)
    except ServiceError as error:
        st.error(str(error))
        return
    _flash("Đã lưu thông tin lớp.")
    st.rerun()


@st.dialog("Thêm sinh viên", on_dismiss="rerun")  # đóng bằng X: hiện SV vừa thêm
def _add_student_dialog(class_id: int) -> None:
    """Nhấn Enter để thêm; "Thêm và nhập tiếp" giữ hộp thoại mở để nhập nhanh cả lớp."""
    if added := st.session_state.pop(_ADDED_KEY, None):
        st.success(f"Đã thêm {added}.")
    round_no = st.session_state.get(_ADD_ROUND_KEY, 0)
    with st.form(f"add_student_{class_id}_{round_no}"):
        code = st.text_input("Mã số", placeholder="Ví dụ: 22520001")
        name = st.text_input("Họ tên", placeholder="Ví dụ: Nguyễn Văn An")
        left, right = st.columns(2)
        keep_open = left.form_submit_button("Thêm và nhập tiếp", type="primary", width="stretch")
        close = right.form_submit_button("Thêm và đóng", width="stretch")
    if not (keep_open or close):
        return
    try:
        with db_session() as db:
            student = classes.add_student(db, class_id, code, name)
    except ServiceError as error:
        st.error(str(error))  # giữ nguyên chữ đã gõ để sửa
        return
    label = classes.student_label(student)
    st.session_state[_ADD_ROUND_KEY] = round_no + 1
    if keep_open:
        st.session_state[_ADDED_KEY] = label
        st.rerun(scope="fragment")
    _flash(f"Đã thêm {label}.")
    st.rerun()


@st.dialog("Sửa sinh viên")
def _edit_student_dialog(student_id: int, student_code: str, full_name: str) -> None:
    with st.form(f"edit_student_{student_id}"):
        code = st.text_input("Mã số", value=student_code)
        name = st.text_input("Họ tên", value=full_name)
        submitted, cancelled = _dialog_buttons("Lưu")
    if cancelled:
        st.rerun()
    if not submitted:
        return
    try:
        with db_session() as db:
            student = classes.update_student(db, student_id, code, name)
    except ServiceError as error:
        st.error(str(error))
        return
    _flash(f"Đã lưu {classes.student_label(student)}.")
    st.rerun()


@st.dialog("Xóa sinh viên")
def _delete_student_dialog(student_id: int, label: str) -> None:
    st.write(f"Xóa **{label}** khỏi lớp?")
    st.caption("Chỉ dùng khi nhập nhầm. Thao tác này không hoàn tác được.")
    left, right = st.columns(2)
    if left.button("Xóa", type="primary", width="stretch"):
        try:
            with db_session() as db:
                classes.delete_student(db, student_id)
        except ServiceError as error:
            st.error(str(error))
            return
        _flash(f"Đã xóa {label}.")
        st.rerun()
    if right.button("Hủy", width="stretch"):
        st.rerun()


def _matches(student: Student, query: str) -> bool:
    query = query.strip().casefold()
    return not query or query in classes.student_label(student).casefold()


def _student_row(student: Student, deletable: bool) -> None:
    # Container ngang không xếp chồng trên điện thoại như st.columns: nút luôn nằm cuối dòng.
    with st.container(border=True, horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(f"**{student.student_code}**", width=CODE_WIDTH)
        st.markdown(student.full_name, width="stretch")
        if st.button(
            "",
            icon=":material/edit:",
            key=f"edit_student_{student.id}",
            help="Sửa",
            type="tertiary",
        ):
            _edit_student_dialog(student.id, student.student_code, student.full_name)
        if st.button(
            "",
            icon=":material/delete:",
            key=f"delete_student_{student.id}",
            type="tertiary",
            disabled=not deletable,
            help="Xóa" if deletable else "Đã có dữ liệu điểm danh nên không xóa được",
        ):
            _delete_student_dialog(student.id, classes.student_label(student))


def _students_section(class_id: int) -> None:
    with db_session() as db:
        students = classes.list_students(db, class_id)
        linked = classes.linked_student_ids(db, class_id)

    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.subheader(f"Danh sách sinh viên ({len(students)})", width="stretch")
        if st.button("Thêm sinh viên", icon=":material/person_add:", type="primary"):
            _add_student_dialog(class_id)
    if not students:
        st.info("Lớp chưa có sinh viên. Bấm **Thêm sinh viên** để nhập danh sách.")
        return

    query = st.text_input(
        "Tìm sinh viên",
        placeholder="Gõ mã số hoặc tên để tìm",
        key=f"student_search_{class_id}",
        label_visibility="collapsed",
        icon=":material/search:",
    )
    shown = [student for student in students if _matches(student, query)]
    if not shown:
        st.info("Không có sinh viên nào khớp.")
        return
    height = LIST_HEIGHT if len(shown) > 10 else "content"
    with st.container(height=height, gap="xsmall"):
        for student in shown:
            _student_row(student, deletable=student.id not in linked)
    st.caption(
        "Sinh viên đã có dữ liệu điểm danh thì không xóa được; "
        "nghỉ giữa kỳ vẫn giữ trong danh sách và bị tính vắng."
    )


def classes_page() -> None:
    st.title("Lớp và sinh viên")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with st.container(horizontal=True, vertical_alignment="bottom"):
        with st.container(width="stretch"), db_session() as db:
            class_ = select_class(db)
        if class_ is not None and st.button("Sửa lớp", icon=":material/edit:"):
            _edit_class_dialog(class_.id, class_.name, class_.course_code, class_.semester)
        if st.button("Lớp mới", icon=":material/add:"):
            _create_class_dialog()
    if class_ is None:
        return
    _students_section(class_.id)


classes_page()
