"""Điểm danh một buổi: xử lý, thêm, xóa ảnh, sửa tay, chạy lại (FR-09 → FR-12, FR-16, FR-18).

Kết quả tự động của buổi luôn được tính lại từ các mặt đã lưu của lần chạy hiện tại
(docs/recognition.md § Lần chạy, tính lại và chạy lại); chỉ bản ghi source auto bị cập nhật.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core import config, storage
from core.db.models import (
    Attendance,
    AttendanceSession,
    ChangeLog,
    Claim,
    DetectedFace,
    FaceTemplate,
    Photo,
    RecognitionRun,
    Student,
)
from core.db.session import blob_to_embedding, embedding_to_blob
from core.recognition import imaging, matching
from core.services import ServiceError
from core.services.classes import get_class, list_students, student_label

if TYPE_CHECKING:
    from core.recognition.engine import FaceEngine

ProgressCallback = Callable[[int, int], None]

UNKNOWN_LABEL = "chưa xác định"
STATUS_LABELS = {"present": "có mặt", "absent": "vắng"}
SOURCE_LABELS = {"auto": "tự động", "claim": "khiếu nại", "manual": "sửa tay"}


@dataclass(frozen=True)
class FaceView:
    face_no: int
    bbox: imaging.BBox
    student_id: int | None
    label: str


@dataclass(frozen=True)
class DisplayImage:
    jpeg: bytes
    width: int
    height: int
    scale: float  # nhân vào bbox (tọa độ ảnh gốc) khi vẽ khung


@dataclass(frozen=True)
class PhotoView:
    photo_id: int
    image_key: str
    uploaded_at: datetime
    faces: list[FaceView]


@dataclass(frozen=True)
class StudentStatus:
    student_id: int
    label: str
    status: str
    source: str


@dataclass(frozen=True)
class SessionResult:
    session_id: int
    session_date: date
    photos: list[PhotoView]
    present: list[StudentStatus]
    absent: list[StudentStatus]
    face_count: int
    recognized_count: int
    unknown_count: int


# ---------- Ảnh hiển thị (giao diện không tự đọc file) ----------


def make_thumbnail(data: bytes) -> np.ndarray:
    """Ảnh RGB thu nhỏ, đã xoay theo EXIF, để xem lại trước khi xử lý."""
    try:
        image = imaging.decode_image(data)
    except ValueError as error:
        raise ServiceError("Có ảnh không đọc được, hãy bỏ ảnh đó ra.") from error
    thumbnail, _ = imaging.resize_for_display(image, config.THUMBNAIL_MAX_SIDE)
    return imaging.bgr_to_rgb(thumbnail)


def load_display_image(image_key: str) -> DisplayImage:
    """Bản hiển thị đã thu nhỏ, nén JPEG để gửi lên trình duyệt nhẹ hơn mảng điểm ảnh."""
    image = imaging.decode_image(storage.read(image_key))
    display, scale = imaging.resize_for_display(image, config.DISPLAY_MAX_SIDE)
    height, width = display.shape[:2]
    jpeg = imaging.encode_jpeg(display, config.JPEG_QUALITY)
    return DisplayImage(jpeg=jpeg, width=width, height=height, scale=scale)


def load_thumbnail(image_key: str) -> bytes:
    """JPEG thu nhỏ của ảnh đã lưu, cho lưới ảnh của buổi (bấm phóng to mới tải bản hiển thị)."""
    image = imaging.decode_image(storage.read(image_key))
    thumbnail, _ = imaging.resize_for_display(image, config.THUMBNAIL_MAX_SIDE)
    return imaging.encode_jpeg(thumbnail, config.JPEG_QUALITY)


# ---------- Buổi học ----------


def list_sessions(db: Session, class_id: int) -> list[AttendanceSession]:
    query = (
        select(AttendanceSession)
        .where(AttendanceSession.class_id == class_id)
        .order_by(AttendanceSession.session_date.desc())
    )
    return list(db.scalars(query))


def find_session(db: Session, class_id: int, session_date: date) -> AttendanceSession | None:
    query = select(AttendanceSession).where(
        AttendanceSession.class_id == class_id, AttendanceSession.session_date == session_date
    )
    return db.scalar(query)


def _get_session(db: Session, session_id: int) -> AttendanceSession:
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise ServiceError("Không tìm thấy buổi học.")
    return session


def _active_templates(db: Session, class_id: int) -> dict[int, np.ndarray]:
    query = (
        select(FaceTemplate.student_id, FaceTemplate.embedding)
        .join(Student, Student.id == FaceTemplate.student_id)
        .where(Student.class_id == class_id, FaceTemplate.is_active.is_(True))
    )
    vectors: dict[int, list[np.ndarray]] = {}
    for student_id, blob in db.execute(query):
        vectors.setdefault(student_id, []).append(blob_to_embedding(blob))
    return {student_id: np.stack(items) for student_id, items in vectors.items()}


def _current_run(db: Session, session: AttendanceSession, det_size: int) -> RecognitionRun:
    """Lần chạy đang dùng của buổi; buổi mới thì tạo lần chạy đầu và áp dụng luôn (FR-09)."""
    if session.current_run_id is not None:
        run = db.get(RecognitionRun, session.current_run_id)
        if run is not None:
            return run
    run = RecognitionRun(
        session_id=session.id,
        det_size=det_size,
        match_threshold=config.MATCH_THRESHOLD,
        applied_at=datetime.now(),
    )
    db.add(run)
    db.flush()
    session.current_run_id = run.id
    return run


def _log_attendance(db: Session, row: Attendance, old: dict[str, str] | None, reason: str) -> None:
    db.add(
        ChangeLog(
            entity="attendance",
            entity_id=row.id,
            old_value=json.dumps(old) if old is not None else None,
            new_value=json.dumps({"status": row.status, "source": row.source}),
            reason=reason,
        )
    )


def _run_faces(db: Session, run_id: int | None) -> list[DetectedFace]:
    """Các mặt của một lần chạy, bỏ mặt thuộc ảnh đã xóa."""
    query = (
        select(DetectedFace)
        .join(Photo, Photo.id == DetectedFace.photo_id)
        .where(DetectedFace.run_id == run_id, Photo.deleted_at.is_(None))
    )
    return list(db.scalars(query))


def _recompute(db: Session, session: AttendanceSession, reason: str) -> None:
    """Gộp lại các mặt của ảnh chưa xóa và cập nhật trạng thái tự động của cả lớp."""
    faces = _run_faces(db, session.current_run_id)

    unknown = [face for face in faces if face.student_id is None]
    embeddings = (
        np.stack([blob_to_embedding(face.embedding) for face in unknown])
        if unknown
        else np.zeros((0, config.EMBEDDING_DIM), dtype=np.float32)
    )
    groups = matching.group_unknown_faces(
        embeddings, [face.photo_id for face in unknown], config.GROUP_THRESHOLD
    )
    for face, group in zip(unknown, groups, strict=True):
        face.person_key = f"unknown-{group + 1}"
    for face in faces:
        if face.student_id is not None:
            face.person_key = f"student-{face.student_id}"

    present_ids = {face.student_id for face in faces if face.student_id is not None}
    existing = {
        row.student_id: row
        for row in db.scalars(select(Attendance).where(Attendance.session_id == session.id))
    }
    for student in list_students(db, session.class_id):
        status = "present" if student.id in present_ids else "absent"
        row = existing.get(student.id)
        if row is None:
            db.add(
                Attendance(
                    session_id=session.id, student_id=student.id, status=status, source="auto"
                )
            )
        elif row.source == "auto" and row.status != status:
            old = {"status": row.status, "source": row.source}
            row.status = status
            _log_attendance(db, row, old, reason)


def _detect_and_store(
    db: Session,
    engine: "FaceEngine",
    run: RecognitionRun,
    photo_id: int,
    image: np.ndarray,
    templates: dict[int, np.ndarray],
    next_no: int,
    saved_keys: list[str],
) -> int:
    """Phát hiện mặt trong một ảnh, ghép 1–1 với ảnh mẫu, lưu mặt cắt và bản ghi vào `run`.

    Trả về số mặt tiếp theo; key file đã ghi được thêm vào `saved_keys` để dọn khi lỗi.
    """
    detected = engine.detect(image)
    face_vectors = (
        np.stack([face.embedding for face in detected])
        if detected
        else np.zeros((0, config.EMBEDDING_DIM), dtype=np.float32)
    )
    scores, student_ids = matching.student_score_matrix(face_vectors, templates)
    matches = matching.greedy_match(scores, run.match_threshold)

    for face_index, face in enumerate(detected):
        crop = imaging.crop_face(image, face.bbox, config.FACE_CROP_MARGIN)
        crop_key = storage.new_key("crops")
        storage.save(crop_key, imaging.encode_jpeg(crop, config.JPEG_QUALITY))
        saved_keys.append(crop_key)
        match = matches.get(face_index)
        x1, y1, x2, y2 = face.bbox
        db.add(
            DetectedFace(
                run_id=run.id,
                photo_id=photo_id,
                face_no=next_no,
                x1=x1,
                y1=y1,
                x2=x2,
                y2=y2,
                embedding=embedding_to_blob(face.embedding),
                crop_key=crop_key,
                student_id=student_ids[match[0]] if match else None,
                score=match[1] if match else None,
            )
        )
        next_no += 1
    return next_no


def add_photos(
    db: Session,
    engine: "FaceEngine",
    class_id: int,
    session_date: date,
    images: list[bytes],
    on_progress: ProgressCallback | None = None,
) -> AttendanceSession:
    """Lưu ảnh và nhận diện vào buổi của ngày `session_date` (tạo buổi nếu chưa có).

    Buổi đã có thì mặt mới ghi vào lần chạy hiện tại, số mặt đánh tiếp (FR-11).
    Có lỗi giữa chừng thì không lưu gì: hủy giao dịch và xóa các file đã ghi.
    """
    if not images:
        raise ServiceError("Chưa chọn ảnh nào.")
    get_class(db, class_id)
    try:
        decoded = [imaging.decode_image(data) for data in images]
    except ValueError as error:
        raise ServiceError("Có ảnh không đọc được, hãy bỏ ảnh đó ra.") from error

    saved_keys: list[str] = []
    try:
        session = find_session(db, class_id, session_date)
        if session is None:
            session = AttendanceSession(class_id=class_id, session_date=session_date)
            db.add(session)
            db.flush()
        run = _current_run(db, session, engine.det_size)
        templates = _active_templates(db, class_id)
        last_no = db.scalar(
            select(func.max(DetectedFace.face_no)).where(DetectedFace.run_id == run.id)
        )
        next_no = (last_no or 0) + 1

        for index, image in enumerate(decoded):
            photo_key = storage.new_key("photos")
            storage.save(photo_key, imaging.encode_jpeg(image, config.JPEG_QUALITY))
            saved_keys.append(photo_key)
            photo = Photo(session_id=session.id, image_key=photo_key)
            db.add(photo)
            db.flush()

            next_no = _detect_and_store(
                db, engine, run, photo.id, image, templates, next_no, saved_keys
            )
            if on_progress is not None:
                on_progress(index + 1, len(decoded))

        db.flush()
        _recompute(db, session, reason=f"Xử lý {len(decoded)} ảnh")
        db.commit()
        return session
    except BaseException:
        # BaseException: Streamlit dừng script bằng ngoại lệ không kế thừa Exception.
        db.rollback()
        for key in saved_keys:
            storage.delete(key)
        raise


def delete_photo(db: Session, photo_id: int) -> None:
    """Đánh dấu xóa ảnh và tính lại từ các ảnh còn lại; không phát hiện lại, giữ số mặt (FR-12).

    Trạng thái do sửa tay hoặc khiếu nại giữ nguyên vì `_recompute` chỉ cập nhật nguồn auto.
    """
    photo = db.get(Photo, photo_id)
    if photo is None or photo.deleted_at is not None:
        raise ServiceError("Ảnh không còn trong buổi.")
    photo.deleted_at = datetime.now()
    _cancel_claims_on_photo(db, photo.id)
    db.flush()
    _recompute(db, _get_session(db, photo.session_id), reason="Xóa ảnh")
    db.commit()


def _cancel_claims_on_photo(db: Session, photo_id: int) -> None:
    """Khiếu nại đang chờ gắn với mặt trong ảnh bị xóa tự hủy kèm lý do (FR-12)."""
    query = (
        select(Claim, DetectedFace.face_no)
        .join(DetectedFace, DetectedFace.id == Claim.detected_face_id)
        .where(DetectedFace.photo_id == photo_id, Claim.status == "pending")
    )
    for claim, face_no in db.execute(query).all():
        claim.status = "cancelled"
        claim.reason = f"Ảnh chứa mặt số {face_no} đã bị admin xóa; hãy gửi lại khiếu nại."
        claim.reviewed_at = datetime.now()


def change_status(
    db: Session, session_id: int, student_id: int, status: str, source: str, reason: str
) -> None:
    """Đặt trạng thái và nguồn cho một sinh viên trong buổi; chưa commit.

    Chỉ ghi lịch sử khi trạng thái hoặc nguồn thật sự đổi (FR-17).
    """
    if status not in STATUS_LABELS:
        raise ServiceError("Trạng thái không hợp lệ.")
    session = _get_session(db, session_id)
    student = db.get(Student, student_id)
    if student is None or student.class_id != session.class_id:
        raise ServiceError("Sinh viên không thuộc lớp của buổi này.")

    row = db.scalar(
        select(Attendance).where(
            Attendance.session_id == session_id, Attendance.student_id == student_id
        )
    )
    old = None if row is None else {"status": row.status, "source": row.source}
    if old == {"status": status, "source": source}:
        return
    if row is None:
        row = Attendance(session_id=session_id, student_id=student_id)
        db.add(row)
    row.status = status
    row.source = source
    db.flush()
    _log_attendance(db, row, old, reason)


def set_manual_status(
    db: Session, session_id: int, student_id: int, status: str, reason: str
) -> None:
    """Admin sửa tay trạng thái; nguồn manual không bị tính lại ghi đè (FR-18)."""
    change_status(db, session_id, student_id, status, "manual", reason.strip() or "Admin sửa tay")
    db.commit()


def get_session_result(db: Session, session_id: int) -> SessionResult:
    """Kết quả buổi cho FR-10: ảnh có khung, danh sách có mặt/vắng và các con số.

    Số khuôn mặt = số sinh viên nhận ra + số người chưa xác định (theo person_key),
    nên một người xuất hiện ở nhiều ảnh chỉ được đếm một lần.
    """
    session = _get_session(db, session_id)
    students = list_students(db, session.class_id)
    labels = {student.id: student_label(student) for student in students}

    photos = list(
        db.scalars(
            select(Photo)
            .where(Photo.session_id == session.id, Photo.deleted_at.is_(None))
            .order_by(Photo.uploaded_at, Photo.id)
        )
    )
    faces_by_photo: dict[int, list[FaceView]] = {photo.id: [] for photo in photos}
    unknown_keys: set[str] = set()
    recognized_ids: set[int] = set()
    face_query = (
        select(DetectedFace)
        .where(
            DetectedFace.run_id == session.current_run_id,
            DetectedFace.photo_id.in_(faces_by_photo.keys()),
        )
        .order_by(DetectedFace.face_no)
    )
    for face in db.scalars(face_query):
        if face.student_id is None:
            unknown_keys.add(face.person_key or f"face-{face.id}")
        else:
            recognized_ids.add(face.student_id)
        faces_by_photo[face.photo_id].append(
            FaceView(
                face_no=face.face_no,
                bbox=(face.x1, face.y1, face.x2, face.y2),
                student_id=face.student_id,
                label=labels.get(face.student_id or 0, UNKNOWN_LABEL),
            )
        )

    rows = {
        row.student_id: row
        for row in db.scalars(select(Attendance).where(Attendance.session_id == session.id))
    }
    present: list[StudentStatus] = []
    absent: list[StudentStatus] = []
    for student in students:
        row = rows.get(student.id)
        # Sinh viên thêm vào lớp sau khi buổi đã xử lý chưa có bản ghi: tính vắng.
        status = row.status if row else "absent"
        item = StudentStatus(student.id, labels[student.id], status, row.source if row else "auto")
        (present if status == "present" else absent).append(item)

    return SessionResult(
        session_id=session.id,
        session_date=session.session_date,
        photos=[
            PhotoView(photo.id, photo.image_key, photo.uploaded_at, faces_by_photo[photo.id])
            for photo in photos
        ],
        present=present,
        absent=absent,
        face_count=len(recognized_ids) + len(unknown_keys),
        recognized_count=len(recognized_ids),
        unknown_count=len(unknown_keys),
    )


# ---------- Chạy lại (FR-16) ----------


@dataclass(frozen=True)
class RerunChange:
    student_id: int
    label: str
    old_status: str
    new_status: str
    source: str  # nguồn hiện tại; claim/manual thì giữ nguyên khi áp dụng
    will_apply: bool


@dataclass(frozen=True)
class RerunDiff:
    run_id: int
    session_id: int
    det_size: int
    match_threshold: float
    created_at: datetime
    old_recognized: int
    new_recognized: int
    changes: list[RerunChange]  # sẽ đổi khi áp dụng
    kept: list[RerunChange]  # khác kết quả mới nhưng giữ nguyên vì do khiếu nại / sửa tay


def rerun_session(
    db: Session,
    engine: "FaceEngine",
    session_id: int,
    on_progress: ProgressCallback | None = None,
) -> int:
    """Phát hiện lại từ ảnh gốc chưa xóa với cấu hình và ảnh mẫu hiện tại (FR-16).

    Kết quả là một lần chạy mới chưa áp dụng (`applied_at` trống), số mặt đánh lại từ 1;
    trạng thái điểm danh chưa đổi cho tới khi gọi `apply_run`. Trả về id lần chạy mới.
    """
    session = _get_session(db, session_id)
    photos = list(
        db.scalars(
            select(Photo)
            .where(Photo.session_id == session.id, Photo.deleted_at.is_(None))
            .order_by(Photo.uploaded_at, Photo.id)
        )
    )
    if not photos:
        raise ServiceError("Buổi này không còn ảnh nào để chạy lại.")

    saved_keys: list[str] = []
    try:
        run = RecognitionRun(
            session_id=session.id, det_size=engine.det_size, match_threshold=config.MATCH_THRESHOLD
        )
        db.add(run)
        db.flush()
        templates = _active_templates(db, session.class_id)
        next_no = 1
        for index, photo in enumerate(photos):
            image = imaging.decode_image(storage.read(photo.image_key))
            next_no = _detect_and_store(
                db, engine, run, photo.id, image, templates, next_no, saved_keys
            )
            if on_progress is not None:
                on_progress(index + 1, len(photos))
        db.commit()
        return run.id
    except BaseException:
        db.rollback()
        for key in saved_keys:
            storage.delete(key)
        raise


def _get_pending_run(db: Session, run_id: int) -> tuple[RecognitionRun, AttendanceSession]:
    run = db.get(RecognitionRun, run_id)
    if run is None:
        raise ServiceError("Không tìm thấy lần chạy lại.")
    if run.applied_at is not None:
        raise ServiceError("Lần chạy lại này đã được áp dụng.")
    session = _get_session(db, run.session_id)
    newer_photo = db.scalar(
        select(Photo.id).where(
            Photo.session_id == session.id,
            Photo.deleted_at.is_(None),
            Photo.uploaded_at > run.created_at,
        )
    )
    if newer_photo is not None:
        raise ServiceError("Buổi đã có ảnh mới sau lần chạy lại này; hãy chạy lại lần nữa.")
    return run, session


def compare_run(db: Session, run_id: int) -> RerunDiff:
    """Bảng khác biệt giữa lần chạy lại và kết quả hiện tại của buổi (FR-16)."""
    run, session = _get_pending_run(db, run_id)
    new_present = {face.student_id for face in _run_faces(db, run.id) if face.student_id}
    old_present = {
        face.student_id for face in _run_faces(db, session.current_run_id) if face.student_id
    }
    rows = {
        row.student_id: row
        for row in db.scalars(select(Attendance).where(Attendance.session_id == session.id))
    }
    changes: list[RerunChange] = []
    kept: list[RerunChange] = []
    for student in list_students(db, session.class_id):
        row = rows.get(student.id)
        old_status, source = (row.status, row.source) if row else ("absent", "auto")
        new_status = "present" if student.id in new_present else "absent"
        if new_status == old_status:
            continue
        will_apply = source == "auto"
        item = RerunChange(
            student.id, student_label(student), old_status, new_status, source, will_apply
        )
        (changes if will_apply else kept).append(item)
    return RerunDiff(
        run_id=run.id,
        session_id=session.id,
        det_size=run.det_size,
        match_threshold=run.match_threshold,
        created_at=run.created_at,
        old_recognized=len(old_present),
        new_recognized=len(new_present),
        changes=changes,
        kept=kept,
    )


def apply_run(db: Session, run_id: int) -> None:
    """Dùng lần chạy lại làm kết quả của buổi; chỉ bản ghi nguồn auto bị cập nhật (FR-16, FR-17)."""
    run, session = _get_pending_run(db, run_id)
    run.applied_at = datetime.now()
    session.current_run_id = run.id
    db.flush()
    _recompute(db, session, reason="Áp dụng chạy lại")
    db.commit()


@dataclass(frozen=True)
class HistoryRow:
    session_date: date
    status: str
    source: str


def student_history(db: Session, student_id: int) -> list[HistoryRow]:
    """Trạng thái điểm danh từng buổi của một sinh viên, buổi mới nhất trước (FR-06)."""
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("Không tìm thấy sinh viên.")
    rows = {
        row.session_id: row
        for row in db.scalars(select(Attendance).where(Attendance.student_id == student_id))
    }
    history: list[HistoryRow] = []
    for session in list_sessions(db, student.class_id):
        row = rows.get(session.id)
        # Chưa có bản ghi (thêm vào lớp sau khi buổi đã xử lý): tính vắng.
        status, source = (row.status, row.source) if row else ("absent", "auto")
        history.append(HistoryRow(session.session_date, status, source))
    return history
