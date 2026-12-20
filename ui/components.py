"""Thành phần dùng chung giữa các trang: CSDL, engine nhận diện, chọn lớp/SV, ảnh có khung."""

import base64
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import plotly.graph_objects as go
import streamlit as st
from sqlalchemy.orm import Session

from core import config
from core.db.models import Class, Student
from core.db.session import SessionLocal
from core.recognition.engine import FaceEngine
from core.services import attendance, classes
from ui.styles import PICK_KEY, PICKED_KEY, THUMB_KEY, TRASH_KEY, ZOOM_KEY

RECOGNIZED_COLOR = "#2e7d32"  # xanh: đã nhận ra
UNKNOWN_COLOR = "#ef6c00"  # cam: chưa xác định
HIGHLIGHT_COLOR = "#1565c0"  # xanh dương: mặt đang chọn
PLOT_WIDTH = 1100  # bề rộng cột ảnh (2/3 trang, layout wide) trên màn hình lớn
ZOOM_DIALOG_WIDTH = 1200  # hộp thoại phóng to ảnh (px), tự co lại trên màn hình hẹp
ZOOM_PLOT_WIDTH = 1150  # bề rộng ảnh trong hộp thoại phóng to (trừ lề của hộp thoại)
CARD_WIDTH = 260  # thẻ ảnh thu nhỏ trong lưới ảnh của buổi
FACE_LEGEND = "Khung xanh: đã nhận ra · khung cam: chưa xác định. Chạm vào khung để xem số và tên."
TABLE_ROW_HEIGHT = 35  # chiều cao một dòng của st.dataframe (kể cả dòng tiêu đề)
LIST_HEIGHT = 600  # chiều cao khung danh sách có mặt / vắng


@contextmanager
def db_session() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


@st.cache_resource(show_spinner="Đang nạp model nhận diện (lần đầu có thể mất vài phút)...")
def get_face_engine() -> FaceEngine:
    """Nạp model một lần cho cả process; chỉ gọi khi thật sự cần nhận diện."""
    return FaceEngine(config.MODEL_NAME, config.MODEL_ROOT, config.DET_SIZE)


def class_label(class_: Class) -> str:
    return f"{class_.name} ({class_.course_code} · {class_.semester})"


def _persisted_widget_key(key: str, valid: list[int], default: int | None) -> str:
    """Key cho widget, giá trị thật lưu ở `key` (không phải key của widget).

    Streamlit xóa trạng thái của widget không hiện trong lần chạy (ví dụ khi đổi trang),
    nên lựa chọn được chép sang `key` để đổi trang vẫn giữ nguyên.
    """
    widget_key = f"{key}__widget"
    if st.session_state.get(key) not in valid:
        st.session_state[key] = default
    st.session_state[widget_key] = st.session_state[key]
    return widget_key


def _remember(key: str) -> None:
    st.session_state[key] = st.session_state[f"{key}__widget"]


def select_class(db: Session, key: str = "class_id") -> Class | None:
    """Chọn lớp; lựa chọn được giữ khi đổi trang."""
    class_list = classes.list_classes(db)
    if not class_list:
        st.info("Chưa có lớp nào.")
        return None
    by_id = {class_.id: class_ for class_ in class_list}
    class_id = st.selectbox(
        "Lớp",
        options=list(by_id),
        format_func=lambda cid: class_label(by_id[cid]),
        key=_persisted_widget_key(key, list(by_id), class_list[0].id),
        on_change=_remember,
        args=(key,),
    )
    return by_id[class_id]


def select_student(
    students: list[Student],
    label: str = "Sinh viên",
    key: str = "",
    notes: dict[int, str] | None = None,
) -> Student | None:
    """Chọn sinh viên, luôn hiện "mã số – họ tên" (FR-03).

    Có `key` thì lựa chọn được giữ khi đổi trang; mặc định chưa chọn ai.
    `notes` (theo id sinh viên) là chú thích ghi thêm sau tên, ví dụ "có mặt" / "vắng".
    """
    if not students:
        st.info("Lớp chưa có sinh viên.")
        return None
    by_id = {student.id: student for student in students}
    # Có key: giá trị ban đầu lấy từ session_state, không truyền index để tránh cảnh báo
    # "đặt giá trị hai lần" của Streamlit; không có key: index=None (chưa chọn ai).
    state = (
        {
            "key": _persisted_widget_key(key, list(by_id), None),
            "on_change": _remember,
            "args": (key,),
        }
        if key
        else {"index": None}
    )
    student_id = st.selectbox(
        label,
        options=list(by_id),
        format_func=lambda sid: (
            classes.student_label(by_id[sid])
            + (f" · {notes[sid]}" if notes and sid in notes else "")
        ),
        placeholder="Gõ mã số hoặc tên để tìm",
        **state,
    )
    return by_id.get(student_id) if student_id is not None else None


@st.cache_data(show_spinner=False, max_entries=200)
def _display_image(image_key: str) -> attendance.DisplayImage:
    # Ảnh đã lưu không bao giờ bị sửa nên cache theo key là an toàn.
    return attendance.load_display_image(image_key)


@st.cache_data(show_spinner=False, max_entries=500)
def _thumbnail_jpeg(image_key: str) -> bytes:
    return attendance.load_thumbnail(image_key)


def _photo_figure(
    photo: attendance.PhotoView, plot_width: int, highlight_face_no: int | None
) -> go.Figure:
    image = _display_image(photo.image_key)
    width, height = image.width, image.height
    source = "data:image/jpeg;base64," + base64.b64encode(image.jpeg).decode("ascii")
    figure = go.Figure(go.Image(source=source, hoverinfo="skip"))
    for face in photo.faces:
        x1, y1, x2, y2 = (value * image.scale for value in face.bbox)
        selected = face.face_no == highlight_face_no
        if selected:
            color = HIGHLIGHT_COLOR
        else:
            color = RECOGNIZED_COLOR if face.student_id is not None else UNKNOWN_COLOR
        # Khung là vùng tô gần trong suốt: rê chuột hoặc chạm vào trong khung mới hiện chữ.
        figure.add_trace(
            go.Scatter(
                x=[x1, x2, x2, x1, x1],
                y=[y1, y1, y2, y2, y1],
                mode="lines",
                fill="toself",
                fillcolor="rgba(21,101,192,0.25)" if selected else "rgba(255,255,255,0.01)",
                line={"color": color, "width": 5 if selected else 2},
                hoveron="fills",
                name=f"Mặt số {face.face_no}: {face.label}",
                hoverlabel={"namelength": -1, "bgcolor": color},
                showlegend=False,
            )
        )
    # Ảnh luôn bám góc trên bên trái; phần thừa (nếu khung hẹp hơn plot_width) nằm phía dưới.
    figure.update_xaxes(visible=False, range=[0, width], constrain="domain", constraintoward="left")
    figure.update_yaxes(
        visible=False,
        range=[height, 0],
        scaleanchor="x",
        constrain="domain",
        constraintoward="top",
    )
    # Plotly không tự co chiều cao theo tỷ lệ ảnh: đặt theo bề rộng khung ảnh trên máy tính.
    figure.update_layout(
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        dragmode=False,
        height=round(plot_width * height / width),
    )
    return figure


def photo_with_faces(
    photo: attendance.PhotoView,
    plot_width: int = PLOT_WIDTH,
    highlight_face_no: int | None = None,
) -> None:
    """Ảnh chỉ có khung quanh mặt, không ghi chữ lên ảnh; số mặt và tên hiện khi rê/chạm (FR-10).

    `highlight_face_no` tô nổi một mặt (mặt admin đang chọn ở trang Ảnh mẫu).
    """
    st.plotly_chart(
        _photo_figure(photo, plot_width, highlight_face_no),
        key=f"photo-{photo.photo_id}",
        config={"displayModeBar": False, "scrollZoom": False},
    )


def _photo_caption(index: int, photo: attendance.PhotoView) -> str:
    unknown = sum(1 for face in photo.faces if face.student_id is None)
    return f"**Ảnh {index}** · {len(photo.faces)} mặt · {unknown} chưa xác định"


@st.dialog("Xem ảnh", width=ZOOM_DIALOG_WIDTH)
def _zoom_photo(photo: attendance.PhotoView, caption: str) -> None:
    st.markdown(f"{caption} · tải lên {photo.uploaded_at:%H:%M}")
    photo_with_faces(photo, ZOOM_PLOT_WIDTH)
    st.caption(FACE_LEGEND)


def photo_gallery(
    photos: list[attendance.PhotoView],
    on_delete: Callable[[int, attendance.PhotoView], None] | None = None,
) -> None:
    """Lưới ảnh thu nhỏ của buổi; bấm vào ảnh mới hiện ảnh có khung và tooltip (FR-10).

    Có `on_delete` (admin) thì mỗi ảnh có nút thùng rác ở góc phải trên, bấm thì gọi
    `on_delete(số thứ tự, ảnh)`. Nút phóng to và thùng rác là st.button được CSS
    (`ui/styles.py`) đặt chồng lên ảnh theo key.
    """
    if not photos:
        st.info("Buổi này không còn ảnh nào.")
        return
    # Container ngang tự xuống dòng: trên điện thoại thẻ không bị bóp nhỏ như trong st.columns.
    with st.container(horizontal=True, gap="small"):
        for index, photo in enumerate(photos, start=1):
            caption = _photo_caption(index, photo)
            with st.container(border=True, width=CARD_WIDTH, gap="small"):
                with st.container(key=f"{THUMB_KEY}{photo.photo_id}"):
                    st.image(_thumbnail_jpeg(photo.image_key), width="stretch")
                    if st.button(":material/zoom_in:", key=f"{ZOOM_KEY}{photo.photo_id}"):
                        _zoom_photo(photo, caption)
                    if on_delete is not None and st.button(
                        ":material/delete:",
                        key=f"{TRASH_KEY}{photo.photo_id}",
                        help="Xóa ảnh",
                    ):
                        on_delete(index, photo)
                st.markdown(caption)


def pick_face_card(
    image: bytes,
    caption: str,
    key: str,
    selected: bool,
    on_pick: Callable[[], None],
    width: int,
) -> None:
    """Ảnh mặt bấm được để chọn (không có chữ trên ảnh); mặt đang chọn có viền xanh đậm."""
    # Thẻ gồm ảnh và chú thích đặt trong một container cố định bề rộng để đặt được vào
    # container ngang tự xuống dòng (xem `photo_gallery`).
    with st.container(width=width, gap="xxsmall"):
        with st.container(key=f"{PICKED_KEY if selected else PICK_KEY}{key}"):
            st.image(image, width="stretch")
            st.button(":material/check_circle:", key=f"facebtn_{key}", on_click=on_pick)
        st.caption(caption)


def stored_image(image_key: str) -> bytes:
    """JPEG của ảnh đã lưu (ảnh mặt, ảnh mẫu) để đưa vào st.image; có cache theo key."""
    return _display_image(image_key).jpeg


def table_height(row_count: int, max_height: int = LIST_HEIGHT) -> int:
    """Bảng co theo số dòng, chỉ cuộn khi dài hơn `max_height` (không hiện dòng trống)."""
    return min(max_height, (row_count + 1) * TABLE_ROW_HEIGHT + 3)


def session_counts(result: attendance.SessionResult) -> None:
    """Các con số của một buổi (FR-10)."""
    # Một dòng chữ thay cho 3 ô metric: trên điện thoại st.columns xếp dọc, chiếm cả màn hình.
    st.markdown(
        f"**{result.face_count}** khuôn mặt · **{result.recognized_count}** nhận ra · "
        f"**{result.unknown_count}** chưa xác định"
    )


def attendance_lists(result: attendance.SessionResult, height: int = LIST_HEIGHT) -> None:
    """Danh sách có mặt / vắng trong khung tự cuộn, để lớp 80 người không làm trang dài ra."""

    def show(items: list[attendance.StudentStatus]) -> None:
        if not items:
            st.caption("Không có ai.")
            return
        rows = [
            {"Sinh viên": item.label, "Nguồn": attendance.SOURCE_LABELS[item.source]}
            for item in items
        ]
        st.dataframe(rows, hide_index=True, width="stretch", height=table_height(len(rows), height))

    present_tab, absent_tab = st.tabs(
        [f"Có mặt ({len(result.present)})", f"Vắng ({len(result.absent)})"]
    )
    with present_tab:
        show(result.present)
    with absent_tab:
        show(result.absent)
