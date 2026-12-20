"""Admin: lấp ô ảnh mẫu từ ảnh lớp (FR-05), duyệt yêu cầu thay ảnh của sinh viên (FR-08)."""

from collections.abc import Callable
from dataclasses import dataclass, replace

import streamlit as st

from core import config
from core.db.models import Student
from core.services import ServiceError, attendance, classes, templates
from ui.components import (
    db_session,
    get_face_engine,
    photo_with_faces,
    select_class,
    select_student,
    stored_image,
)

VIEWS = ["Lấp ô từ ảnh lớp", "Duyệt yêu cầu", "Xóa ảnh mẫu"]
SOURCES = ["Ảnh buổi đã điểm danh", "Upload ảnh mới"]
_VIEW_KEY = "templates_view"
_SOURCE_KEY = "templates_source"
_UPLOADED_KEY = "templates_uploaded_faces"
_FOCUS_KEY = "templates_focus"
CROP_WIDTH = 96  # bề rộng ảnh mặt trong lưới chọn
PREVIEW_WIDTH = 144  # ảnh mặt đang chọn để gán
# Một bộ lọc cho cả hai phía: mặt chưa xác định đi cùng sinh viên vắng (tìm người còn thiếu),
# mặt đã nhận ra đi cùng sinh viên có mặt (kiểm tra nhận đúng chưa).
FOCUS = {"all": "Tất cả", "missing": "Chưa xác định · Vắng", "matched": "Đã nhận ra · Có mặt"}


@dataclass(frozen=True)
class FaceOption:
    face_no: int
    image: bytes
    label: str  # tên đã nhận ra hoặc "chưa xác định"; ảnh upload mới thì để trống
    student_id: int | None = None  # sinh viên mà mặt này đang được nhận ra


Assign = Callable[[int, int, int], None]  # (vị trí mặt trong danh sách, student_id, ô)


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _face_visible(focus: str, student_id: int | None) -> bool:
    return focus == "all" or (focus == "matched") == (student_id is not None)


def _student_visible(focus: str, status: str) -> bool:
    return focus == "all" or (focus == "matched") == (status == "present")


def _focus_choice(candidates: list[templates.FaceCandidate], statuses: dict[int, str]) -> str:
    """Bộ lọc chung cho mặt và sinh viên của buổi đang xem, kèm dòng đếm kết quả."""
    st.session_state.setdefault(_FOCUS_KEY, "all")
    focus = (
        st.segmented_control("Hiển thị", options=list(FOCUS), format_func=FOCUS.get, key=_FOCUS_KEY)
        or "all"
    )
    faces = sum(_face_visible(focus, c.student_id) for c in candidates)
    students = sum(_student_visible(focus, status) for status in statuses.values())
    st.caption(f"{faces} mặt · {students} sinh viên")
    return focus


def _student_panel(
    student: Student, slots: list[templates.SlotView], faces: list[FaceOption]
) -> None:
    """Ảnh mẫu đang có và mặt đang được nhận ra của sinh viên, để đối chiếu trước khi gán."""
    filled = [slot for slot in slots if slot.image_key]
    if filled:
        st.caption("Ảnh mẫu hiện có")
        st.image(
            [stored_image(slot.image_key) for slot in filled if slot.image_key],
            caption=[f"Ô {slot.slot}" for slot in filled],
            width=CROP_WIDTH,
        )
    else:
        st.caption("Sinh viên chưa có ảnh mẫu nào.")
    owned = [face for face in faces if face.student_id == student.id]
    if owned:
        st.caption("Mặt đang được nhận là sinh viên này trong ảnh")
        st.image(
            [face.image for face in owned],
            caption=[f"Số {face.face_no}" for face in owned],
            width=CROP_WIDTH,
        )


def _slot_choice(student: Student, slots: list[templates.SlotView], key: str) -> int:
    """Ô nhận ảnh: ô trống đầu tiên; chỉ hỏi khi cả các ô đều đã có ảnh (chọn ô để thay)."""
    for slot in slots:
        if not slot.image_key:
            return slot.slot
    return st.radio(
        "Các ô đều đã có ảnh, thay ảnh ở",
        options=[slot.slot for slot in slots],
        format_func=lambda n: f"Ô {n}",
        horizontal=True,
        key=f"{key}_{student.id}",
    )


def _assign_form(
    all_faces: list[FaceOption],
    students: list[Student],
    assign: Assign,
    key: str,
    focus: str = "all",
    statuses: dict[int, str] | None = None,
) -> None:
    """Chọn số mặt → sinh viên, rồi gán; bên dưới là lưới các mặt đã đánh số.

    `focus` lọc cả mặt lẫn sinh viên; `statuses` (có mặt / vắng theo sinh viên, chỉ có khi xem
    ảnh của một buổi) cho biết trạng thái dùng để lọc sinh viên và ghi kèm tên.
    """
    if not all_faces:
        st.info("Ảnh này không có mặt nào.")
        return
    faces = [face for face in all_faces if _face_visible(focus, face.student_id)]
    if not faces:
        st.info("Không có mặt nào khớp bộ lọc.")
        return
    by_no = {face.face_no: index for index, face in enumerate(faces)}
    face_no = st.selectbox(
        "Mặt số",
        options=list(by_no),
        format_func=lambda n: (
            f"Mặt số {n}" + (f" · {faces[by_no[n]].label}" if faces[by_no[n]].label else "")
        ),
        key=f"{key}_face",
    )
    preview, form = st.columns([1, 3])
    preview.image(faces[by_no[face_no]].image, width=PREVIEW_WIDTH)
    with form:
        notes = None
        if statuses is not None:
            students = [s for s in students if _student_visible(focus, statuses[s.id])]
            notes = {sid: attendance.STATUS_LABELS[status] for sid, status in statuses.items()}
            if not students:
                st.info("Không có sinh viên nào khớp bộ lọc.")
        student = select_student(students, key=f"{key}_student", notes=notes) if students else None
        if student is not None:
            with db_session() as db:
                slots = templates.get_student_slots(db, student.id)
            _student_panel(student, slots, all_faces)
            slot = _slot_choice(student, slots, key=f"{key}_slot")
            if st.button("Gán mặt này làm ảnh mẫu", type="primary", key=f"{key}_assign"):
                try:
                    assign(by_no[face_no], student.id, slot)
                except ServiceError as error:
                    st.error(str(error))
                else:
                    _flash(
                        f"Đã gán mặt số {face_no} cho {classes.student_label(student)} "
                        f"vào ô {slot}."
                    )
                    st.rerun()

    st.caption("Các mặt trong ảnh")
    with st.container(height=420):
        grid = st.columns(6)
        for index, face in enumerate(faces):
            caption = f"Số {face.face_no}" + (f" · {face.label}" if face.label else "")
            grid[index % 6].image(face.image, caption=caption, width=CROP_WIDTH)


def _from_session(class_id: int, students: list[Student]) -> None:
    with db_session() as db:
        sessions = attendance.list_sessions(db, class_id)
    if not sessions:
        st.info("Lớp chưa có buổi nào được điểm danh.")
        return
    dates = {session.id: session.session_date for session in sessions}
    left, right = st.columns(2)
    session_id = left.selectbox(
        "Buổi học", options=list(dates), format_func=lambda sid: f"{dates[sid]:%d/%m/%Y}"
    )
    with db_session() as db:
        result = attendance.get_session_result(db, session_id)
    if not result.photos:
        st.info("Buổi này không còn ảnh nào.")
        return
    photos = {photo.photo_id: (index, photo) for index, photo in enumerate(result.photos, 1)}
    photo_id = right.selectbox(
        "Ảnh",
        options=list(photos),
        format_func=lambda pid: f"Ảnh {photos[pid][0]} · {len(photos[pid][1].faces)} mặt",
    )
    with db_session() as db:
        candidates = templates.list_photo_faces(db, photo_id)

    def assign(index: int, student_id: int, slot: int) -> None:
        with db_session() as db:
            templates.assign_detected_face(db, candidates[index].face_id, student_id, slot)

    statuses = {item.student_id: item.status for item in result.present + result.absent}
    focus = _focus_choice(candidates, statuses)
    photo = photos[photo_id][1]
    shown = replace(photo, faces=[f for f in photo.faces if _face_visible(focus, f.student_id)])

    photo_column, form_column = st.columns([3, 2], gap="large")
    with photo_column:
        photo_with_faces(shown)
        st.caption("Chạm vào khung để xem số mặt.")
    with form_column:
        options = [
            FaceOption(c.face_no, stored_image(c.crop_key), c.label, c.student_id)
            for c in candidates
        ]
        _assign_form(
            options,
            students,
            assign,
            key=f"session_{photo_id}",
            focus=focus,
            statuses=statuses,
        )


def _from_upload(students: list[Student]) -> None:
    file = st.file_uploader("Ảnh lớp", type=["jpg", "jpeg", "png", "webp"])
    if file is None:
        st.session_state.pop(_UPLOADED_KEY, None)
        return
    stored = st.session_state.get(_UPLOADED_KEY)
    if stored is None or stored[0] != file.file_id:
        if not st.button("Tìm mặt trong ảnh", type="primary"):
            return
        try:
            with st.spinner("Đang tìm mặt..."):
                faces = templates.detect_uploaded_faces(get_face_engine(), file.getvalue())
        except ServiceError as error:
            st.error(str(error))
            return
        # Giữ kết quả trong phiên: ảnh chưa được lưu cho tới khi gán vào ô.
        stored = (file.file_id, faces)
        st.session_state[_UPLOADED_KEY] = stored
    faces = stored[1]

    def assign(index: int, student_id: int, slot: int) -> None:
        with db_session() as db:
            templates.assign_uploaded_face(db, faces[index], student_id, slot)

    options = [FaceOption(face.face_no, face.crop_jpeg, "") for face in faces]
    with st.columns([3, 2])[0]:
        _assign_form(options, students, assign, key=f"upload_{file.file_id}")


def _fill_section(class_id: int) -> None:
    st.caption(
        "Gán từng mặt cho sinh viên; ô đã có ảnh sẽ bị thay ngay (ảnh cũ vẫn giữ trong lịch sử). "
        "Ảnh mẫu mới có tác dụng với các buổi xử lý sau."
    )
    with db_session() as db:
        students = classes.list_students(db, class_id)
    if not students:
        st.info("Lớp chưa có sinh viên.")
        return
    st.session_state.setdefault(_SOURCE_KEY, SOURCES[0])
    source = st.segmented_control("Nguồn ảnh", options=SOURCES, key=_SOURCE_KEY)
    if source == SOURCES[1]:
        _from_upload(students)
    else:
        _from_session(class_id, students)


@st.dialog("Xóa ảnh mẫu")
def _confirm_clear_slot(student_id: int, label: str, slot: int) -> None:
    st.write(f"Xóa ảnh ở **ô {slot}** của **{label}**?")
    st.caption(
        "Ô trở về trống, các ô khác giữ nguyên. Các buổi đã điểm danh không bị tính lại; "
        "chạy lại buổi đó nếu cần. Ảnh vẫn được giữ trong lịch sử."
    )
    left, right = st.columns(2)
    if left.button("Xóa ảnh", type="primary", width="stretch"):
        try:
            with db_session() as db:
                templates.clear_slot(db, student_id, slot)
        except ServiceError as error:
            st.error(str(error))
            return
        _flash(f"Đã xóa ảnh ô {slot} của {label}.")
        st.rerun()
    if right.button("Hủy", width="stretch"):
        st.rerun()


def _manage_section(students: list[Student]) -> None:
    st.caption("Xóa ảnh mẫu gán nhầm hoặc không dùng được. Muốn đổi sang ảnh khác, dùng mục lấp ô.")
    student = select_student(students, key="templates_manage_student")
    if student is None:
        return
    with db_session() as db:
        slots = templates.get_student_slots(db, student.id)
    label = classes.student_label(student)
    for column, slot in zip(st.columns(config.TEMPLATE_SLOTS), slots, strict=True):
        with column:
            st.markdown(f"**Ô {slot.slot}**")
            if slot.image_key:
                st.image(stored_image(slot.image_key), width=PREVIEW_WIDTH)
                if st.button("Xóa ảnh", key=f"clear_{student.id}_{slot.slot}"):
                    _confirm_clear_slot(student.id, label, slot.slot)
            else:
                st.caption("chưa có")


def _review(request_id: int, approve: bool, message: str) -> None:
    try:
        with db_session() as db:
            if approve:
                templates.approve_request(db, request_id)
            else:
                templates.reject_request(db, request_id)
    except ServiceError as error:
        st.error(str(error))
        return
    _flash(message)
    st.rerun()


def _review_section(requests: list[templates.RequestView]) -> None:
    if not requests:
        st.info("Không có yêu cầu nào đang chờ duyệt.")
        return
    for request in requests:
        with st.container(border=True):
            st.markdown(
                f"**{request.student_label}** · ô {request.slot} · "
                f"gửi lúc {request.created_at:%H:%M %d/%m/%Y}"
            )
            new_column, current_column, info_column = st.columns([1, 1, 2])
            new_column.image(stored_image(request.image_key), caption="Ảnh mới", width=160)
            if request.current_image_key:
                current_column.image(
                    stored_image(request.current_image_key),
                    caption=f"Ảnh hiện tại ô {request.slot}",
                    width=160,
                )
            else:
                current_column.caption(f"Ô {request.slot} chưa có ảnh.")
            with info_column:
                if request.similarities:
                    st.write(
                        "Độ giống với ảnh mẫu đang có: "
                        + " · ".join(
                            f"ô {s.slot}: {s.similarity:.2f}" for s in request.similarities
                        )
                    )
                else:
                    st.write("Sinh viên chưa có ảnh mẫu nào để so.")
                if request.low_similarity:
                    st.warning(
                        "Ảnh mới không giống ảnh mẫu nào "
                        f"(dưới {config.TEMPLATE_SIMILARITY_WARN:.2f}). "
                        "Kiểm tra có đúng người không trước khi duyệt."
                    )
                approve_column, reject_column = st.columns(2)
                if approve_column.button(
                    "Duyệt, thay ô", type="primary", key=f"approve_{request.request_id}"
                ):
                    _review(
                        request.request_id,
                        approve=True,
                        message=f"Đã thay ô {request.slot} của {request.student_label}.",
                    )
                if reject_column.button("Từ chối", key=f"reject_{request.request_id}"):
                    _review(
                        request.request_id,
                        approve=False,
                        message=f"Đã từ chối yêu cầu của {request.student_label}.",
                    )


def templates_page() -> None:
    st.title("Ảnh mẫu")
    if message := st.session_state.pop("flash", None):
        st.success(message)

    with st.columns([2, 1])[0], db_session() as db:
        class_ = select_class(db)
    if class_ is None:
        return
    with db_session() as db:
        requests = templates.list_pending_requests(db, class_.id)

    st.session_state.setdefault(_VIEW_KEY, VIEWS[0])
    # Nhãn cố định để giữ lựa chọn qua các lần chạy lại; số yêu cầu ghi ở dòng bên dưới.
    view = st.segmented_control("Mục", options=VIEWS, key=_VIEW_KEY, label_visibility="collapsed")
    if requests:
        st.caption(f"Có {len(requests)} yêu cầu thay ảnh đang chờ duyệt.")
    if view == VIEWS[1]:
        _review_section(requests)
    elif view == VIEWS[2]:
        with db_session() as db:
            students = classes.list_students(db, class_.id)
        _manage_section(students)
    else:
        _fill_section(class_.id)


templates_page()
