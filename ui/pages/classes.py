"""Admin: tạo, sửa lớp; thêm, sửa, xóa sinh viên (FR-02, FR-03)."""

import streamlit as st

from core.services import ServiceError, classes
from ui.components import db_session, select_class, select_student, table_height


def _create_class_form(expanded: bool) -> None:
    with st.expander("➕ Tạo lớp mới", expanded=expanded):
        with st.form("create_class", clear_on_submit=True):
            name = st.text_input("Tên lớp")
            course_code = st.text_input("Mã học phần")
            semester = st.text_input("Học kỳ", placeholder="Ví dụ: HK1 2026-2027")
            if st.form_submit_button("Tạo lớp", type="primary"):
                try:
                    with db_session() as db:
                        class_ = classes.create_class(db, name, course_code, semester)
                except ServiceError as error:
                    st.error(str(error))
                else:
                    st.session_state["class_id"] = class_.id
                    st.session_state["flash"] = f"Đã tạo lớp {class_.name}."
                    st.rerun()


def _edit_class_form(class_id: int, name: str, course_code: str, semester: str) -> None:
    with st.expander("✏️ Sửa thông tin lớp"):
        with st.form(f"edit_class_{class_id}"):
            new_name = st.text_input("Tên lớp", value=name)
            new_code = st.text_input("Mã học phần", value=course_code)
            new_semester = st.text_input("Học kỳ", value=semester)
            if st.form_submit_button("Lưu"):
                try:
                    with db_session() as db:
                        classes.update_class(db, class_id, new_name, new_code, new_semester)
                except ServiceError as error:
                    st.error(str(error))
                else:
                    st.session_state["flash"] = "Đã lưu thông tin lớp."
                    st.rerun()


def _add_student_form(class_id: int) -> None:
    # Chỉ đổi key form (làm trống ô nhập) khi thêm thành công; báo lỗi thì giữ chữ đã gõ.
    round_no = st.session_state.get("add_student_round", 0)
    with st.form(f"add_student_{class_id}_{round_no}"):
        st.markdown("**Thêm sinh viên**")
        left, right = st.columns([1, 2])
        code = left.text_input("Mã số")
        name = right.text_input("Họ tên")
        if st.form_submit_button("Thêm", type="primary"):
            try:
                with db_session() as db:
                    student = classes.add_student(db, class_id, code, name)
            except ServiceError as error:
                st.error(str(error))
            else:
                st.session_state["add_student_round"] = round_no + 1
                st.session_state["flash"] = f"Đã thêm {classes.student_label(student)}."
                st.rerun()


def _edit_student_section(class_id: int) -> None:
    st.markdown("**Sửa hoặc xóa sinh viên**")
    with db_session() as db:
        student = select_student(classes.list_students(db, class_id), key=f"edit_sv_{class_id}")
        if student is None:
            return
        deletable = not classes.has_linked_data(db, student.id)

    with st.form(f"edit_student_{student.id}"):
        left, right = st.columns([1, 2])
        code = left.text_input("Mã số", value=student.student_code)
        name = right.text_input("Họ tên", value=student.full_name)
        if st.form_submit_button("Lưu"):
            try:
                with db_session() as db:
                    classes.update_student(db, student.id, code, name)
            except ServiceError as error:
                st.error(str(error))
            else:
                st.session_state["flash"] = "Đã lưu thông tin sinh viên."
                st.rerun()

    if deletable:
        if st.button("🗑️ Xóa sinh viên này (chỉ dùng khi nhập nhầm)"):
            _confirm_delete_student(student.id, classes.student_label(student))
    else:
        st.caption(
            "Sinh viên đã có dữ liệu điểm danh nên không xóa được; "
            "nghỉ giữa kỳ thì vẫn giữ trong danh sách và bị tính vắng."
        )


@st.dialog("Xóa sinh viên")
def _confirm_delete_student(student_id: int, label: str) -> None:
    st.write(f"Xóa **{label}** khỏi lớp?")
    left, right = st.columns(2)
    if left.button("Xóa", type="primary", width="stretch"):
        try:
            with db_session() as db:
                classes.delete_student(db, student_id)
        except ServiceError as error:
            st.error(str(error))
            return
        st.session_state["flash"] = f"Đã xóa {label}."
        st.rerun()
    if right.button("Hủy", width="stretch"):
        st.rerun()


def classes_page() -> None:
    st.title("Lớp và sinh viên")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with db_session() as db:
        has_classes = bool(classes.list_classes(db))
    # Cột trái: danh sách và sinh viên; cột phải: tạo, sửa lớp. Điện thoại tự xếp chồng.
    main_column, side_column = st.columns([2, 1], gap="large")
    with side_column:
        _create_class_form(expanded=not has_classes)
    with main_column, db_session() as db:
        class_ = select_class(db)
        students = classes.list_students(db, class_.id) if class_ else []
    if class_ is None:
        return
    with side_column:
        _edit_class_form(class_.id, class_.name, class_.course_code, class_.semester)

    with main_column:
        st.subheader(f"Danh sách sinh viên ({len(students)})")
        if students:
            rows = [{"Mã số": s.student_code, "Họ tên": s.full_name} for s in students]
            st.dataframe(rows, hide_index=True, width="stretch", height=table_height(len(rows)))
        _add_student_form(class_.id)
        _edit_student_section(class_.id)


classes_page()
