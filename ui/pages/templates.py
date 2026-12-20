"""Admin: lấp ô ảnh mẫu từ ảnh lớp (FR-05), duyệt yêu cầu thay ảnh của sinh viên (FR-08)."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial

import streamlit as st

from core import config
from core.db.models import Student
from core.services import ServiceError, attendance, classes, templates
from ui.components import (
    db_session,
    get_face_engine,
    photo_with_faces,
    pick_face_card,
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
CROP_WIDTH = 120  # bề rộng ảnh mặt trong lưới chọn
GRID_HEIGHT = 420
PHOTO_PLOT_WIDTH = 850  # bề rộng ảnh lớp (nửa trang, layout wide) để khung Plotly khớp chiều cao
PREVIEW_WIDTH = 144  # ảnh mặt đang chọn và ảnh ô hiện tại trong khung so sánh
SLOT_WIDTH = 96  # ảnh các ô hiện có của sinh viên
SUGGESTED_FACES = 3  # số mặt giống nhất được đánh dấu "gợi ý"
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
Score = Callable[[int], dict[int, float]]  # student_id → {số mặt: độ giống với ảnh mẫu}


def _flash(message: str) -> None:
    st.session_state["flash"] = message


def _face_key(key: str) -> str:
    """Key lưu số mặt đang chọn; ảnh lớn đọc key này để tô nổi khung mặt đó."""
    return f"{key}_face"


def _pick_face(face_key: str, face_no: int) -> None:
    st.session_state[face_key] = face_no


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


def _show_slots(slots: list[templates.SlotView]) -> None:
    """Ảnh mẫu hiện có của sinh viên, để đối chiếu với mặt định gán."""
    # Container ngang (không dùng st.columns): cột hẹp làm ảnh đè lên chữ của ô bên cạnh.
    with st.container(horizontal=True, gap="small"):
        for slot in slots:
            with st.container(width=SLOT_WIDTH, gap="xxsmall"):
                if slot.image_key:
                    st.image(stored_image(slot.image_key), width="stretch")
                    st.caption(f"Ô {slot.slot}")
                else:
                    st.caption(f"Ô {slot.slot} · trống")


def _face_caption(
    face: FaceOption, scores: dict[int, float], suggested: set[int], student_id: int | None
) -> str:
    parts = [f"Số {face.face_no}"]
    if face.face_no in scores:
        parts.append(
            f"giống {scores[face.face_no]:.2f}" + (" ★" if face.face_no in suggested else "")
        )
    if face.student_id is not None:
        # Mặt đang được nhận là chính sinh viên này: đối chiếu với ảnh mẫu sai người.
        parts.append(
            "đã nhận là sinh viên này"
            if face.student_id == student_id
            else f"đang nhận là {face.label}"
        )
    return " · ".join(parts)


def _compare_and_assign(
    face: FaceOption,
    student: Student,
    slot: templates.SlotView,
    similarity: float | None,
    assign: Assign,
    index: int,
    face_key: str,
) -> None:
    """Ảnh mặt mới cạnh ảnh ô hiện tại, cảnh báo nếu đáng ngờ, rồi gán."""
    label = classes.student_label(student)
    st.markdown(f"**Mặt số {face.face_no} → {label} · ô {slot.slot}**")
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.image(face.image, caption="Mặt mới", width=PREVIEW_WIDTH)
        st.markdown("### ➜")
        if slot.image_key:
            st.image(stored_image(slot.image_key), caption="Ảnh ô hiện tại", width=PREVIEW_WIDTH)
        else:
            st.caption(f"Ô {slot.slot} đang trống")
    if face.student_id is not None and face.student_id != student.id:
        st.warning(
            f"Mặt này đang được nhận là **{face.label}**, không phải {label}. "
            "Kiểm tra kỹ trước khi gán."
        )
    if similarity is not None and similarity < config.TEMPLATE_SIMILARITY_WARN:
        st.warning(
            f"Mặt này không giống ảnh mẫu nào của {label} (độ giống {similarity:.2f}, "
            f"dưới {config.TEMPLATE_SIMILARITY_WARN:.2f}). Có thể là người khác."
        )
    if st.button(
        f"Gán mặt số {face.face_no} vào ô {slot.slot}",
        type="primary",
        key=f"{face_key}_assign",
    ):
        try:
            assign(index, student.id, slot.slot)
        except ServiceError as error:
            st.error(str(error))
        else:
            st.session_state.pop(face_key, None)
            _flash(f"Đã gán mặt số {face.face_no} cho {label} vào ô {slot.slot}.")
            st.rerun()


def _assign_form(
    all_faces: list[FaceOption],
    students: list[Student],
    assign: Assign,
    score: Score,
    key: str,
    focus: str = "all",
    statuses: dict[int, str] | None = None,
) -> None:
    """Chọn sinh viên → xem ảnh mẫu hiện có → bấm vào mặt → so sánh → gán.

    Có ảnh mẫu thì các mặt được xếp theo độ giống với sinh viên đó, giảm nhầm người.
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
    face_key = _face_key(key)

    notes = None
    if statuses is not None:
        students = [s for s in students if _student_visible(focus, statuses[s.id])]
        notes = {sid: attendance.STATUS_LABELS[status] for sid, status in statuses.items()}
        if not students:
            st.info("Không có sinh viên nào khớp bộ lọc.")
    student = (
        select_student(students, label="Gán cho sinh viên", key=f"{key}_student", notes=notes)
        if students
        else None
    )
    slots: list[templates.SlotView] = []
    scores: dict[int, float] = {}
    slot_no = 0
    if student is not None:
        with db_session() as db:
            slots = templates.get_student_slots(db, student.id)
        scores = score(student.id)
        _show_slots(slots)
        slot_no = _slot_choice(student, slots, key=f"{key}_slot")
    else:
        st.caption("Chọn sinh viên trước, rồi bấm vào đúng mặt của họ.")

    order = sorted(faces, key=lambda f: -scores.get(f.face_no, 0.0)) if scores else faces
    suggested = {face.face_no for face in order[:SUGGESTED_FACES]} if scores else set()
    selected = st.session_state.get(face_key)
    st.markdown("**Bấm vào mặt của sinh viên**" + (" (đã xếp theo độ giống)" if scores else ""))
    with st.container(height=GRID_HEIGHT):
        with st.container(horizontal=True, gap="small"):
            for face in order:
                pick_face_card(
                    face.image,
                    _face_caption(face, scores, suggested, student.id if student else None),
                    key=f"{key}_{face.face_no}",
                    selected=face.face_no == selected,
                    on_pick=partial(_pick_face, face_key, face.face_no),
                    width=CROP_WIDTH,
                )

    # Chỉ số trong danh sách đầy đủ (không phải danh sách đã lọc): `assign` tra theo danh sách này.
    chosen = next(
        (i for i, face in enumerate(all_faces) if face.face_no == selected and face in faces), None
    )
    if student is None or chosen is None:
        return
    _compare_and_assign(
        all_faces[chosen],
        student,
        slots[slot_no - 1],
        scores.get(all_faces[chosen].face_no),
        assign,
        chosen,
        face_key,
    )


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

    def score(student_id: int) -> dict[int, float]:
        with db_session() as db:
            return templates.score_faces(db, student_id, candidates)

    key = f"session_{photo_id}"
    statuses = {item.student_id: item.status for item in result.present + result.absent}
    focus = _focus_choice(candidates, statuses)
    photo = photos[photo_id][1]
    shown = replace(photo, faces=[f for f in photo.faces if _face_visible(focus, f.student_id)])

    photo_column, form_column = st.columns(2, gap="large")
    with photo_column:
        # Mặt đang chọn ở form được tô nổi để đối chiếu vị trí ngồi.
        photo_with_faces(
            shown,
            plot_width=PHOTO_PLOT_WIDTH,
            highlight_face_no=st.session_state.get(_face_key(key)),
        )
        st.caption("Chạm vào khung để xem số mặt.")
    with form_column:
        options = [
            FaceOption(c.face_no, stored_image(c.crop_key), c.label, c.student_id)
            for c in candidates
        ]
        _assign_form(options, students, assign, score, key=key, focus=focus, statuses=statuses)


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

    def score(student_id: int) -> dict[int, float]:
        with db_session() as db:
            return templates.score_faces(db, student_id, faces)

    options = [FaceOption(face.face_no, face.crop_jpeg, "", None) for face in faces]
    with st.columns(2)[0]:
        _assign_form(options, students, assign, score, key=f"upload_{file.file_id}")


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
