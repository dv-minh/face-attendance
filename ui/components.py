"""Thành phần dùng chung giữa các trang: CSDL, engine nhận diện, chọn lớp/SV, ảnh có khung."""

import base64
from collections.abc import Iterator
from contextlib import contextmanager

import plotly.graph_objects as go
import streamlit as st
from sqlalchemy.orm import Session

from core import config
from core.db.models import Class, Student
from core.db.session import SessionLocal
from core.recognition.engine import FaceEngine
from core.services import attendance, classes

RECOGNIZED_COLOR = "#2e7d32"  # xanh: đã nhận ra
UNKNOWN_COLOR = "#ef6c00"  # cam: chưa xác định
PLOT_WIDTH = 1100  # bề rộng cột ảnh (2/3 trang, layout wide) trên màn hình lớn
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


def _photo_figure(photo: attendance.PhotoView) -> go.Figure:
    image = _display_image(photo.image_key)
    width, height = image.width, image.height
    source = "data:image/jpeg;base64," + base64.b64encode(image.jpeg).decode("ascii")
    figure = go.Figure(go.Image(source=source, hoverinfo="skip"))
    for face in photo.faces:
        x1, y1, x2, y2 = (value * image.scale for value in face.bbox)
        color = RECOGNIZED_COLOR if face.student_id is not None else UNKNOWN_COLOR
        # Khung là vùng tô gần trong suốt: rê chuột hoặc chạm vào trong khung mới hiện chữ.
        figure.add_trace(
            go.Scatter(
                x=[x1, x2, x2, x1, x1],
                y=[y1, y1, y2, y2, y1],
                mode="lines",
                fill="toself",
                fillcolor="rgba(255,255,255,0.01)",
                line={"color": color, "width": 2},
                hoveron="fills",
                name=f"Mặt số {face.face_no}: {face.label}",
                hoverlabel={"namelength": -1, "bgcolor": color},
                showlegend=False,
            )
        )
    # Ảnh luôn bám góc trên bên trái; phần thừa (nếu cột hẹp hơn PLOT_WIDTH) nằm phía dưới.
    figure.update_xaxes(visible=False, range=[0, width], constrain="domain", constraintoward="left")
    figure.update_yaxes(
        visible=False,
        range=[height, 0],
        scaleanchor="x",
        constrain="domain",
        constraintoward="top",
    )
    # Plotly không tự co chiều cao theo tỷ lệ ảnh: đặt theo bề rộng cột ảnh trên máy tính.
    figure.update_layout(
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        dragmode=False,
        height=round(PLOT_WIDTH * height / width),
    )
    return figure


def photo_with_faces(photo: attendance.PhotoView) -> None:
    """Ảnh chỉ có khung quanh mặt, không ghi chữ lên ảnh; số mặt và tên hiện khi rê/chạm (FR-10)."""
    st.plotly_chart(
        _photo_figure(photo),
        key=f"photo-{photo.photo_id}",
        config={"displayModeBar": False, "scrollZoom": False},
    )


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
