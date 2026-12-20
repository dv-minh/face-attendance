"""Ô ảnh mẫu và yêu cầu thay ảnh (FR-04 → FR-08, FR-17 phần ảnh mẫu).

Mỗi sinh viên có tối đa `config.TEMPLATE_SLOTS` ô; mỗi ô chỉ có 1 bản is_active.
Thay ô thì bản cũ chuyển is_active = False (giữ trong lịch sử) và ghi `change_log`.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import config, storage
from core.db.models import (
    AttendanceSession,
    ChangeLog,
    DetectedFace,
    FaceTemplate,
    Photo,
    Student,
    TemplateRequest,
)
from core.db.session import blob_to_embedding, embedding_to_blob
from core.recognition import imaging, matching
from core.services import ServiceError
from core.services.classes import student_label

if TYPE_CHECKING:
    from core.recognition.engine import FaceEngine


@dataclass(frozen=True)
class SlotView:
    slot: int
    image_key: str | None  # None = ô chưa có ảnh
    source: str | None
    has_pending_request: bool


@dataclass(frozen=True)
class FaceCandidate:
    """Một mặt trong ảnh buổi học, để admin gán vào ô ảnh mẫu (FR-05)."""

    face_id: int
    face_no: int
    crop_key: str
    student_id: int | None
    label: str
    embedding: np.ndarray


@dataclass(frozen=True)
class UploadedFace:
    """Mặt trong ảnh admin vừa upload; chưa lưu gì cho tới khi gán vào ô."""

    face_no: int
    embedding: np.ndarray
    crop_jpeg: bytes


@dataclass(frozen=True)
class SlotSimilarity:
    slot: int
    similarity: float


@dataclass(frozen=True)
class RequestView:
    request_id: int
    student_id: int
    student_label: str
    slot: int
    image_key: str
    current_image_key: str | None
    similarities: list[SlotSimilarity]
    low_similarity: bool  # ảnh mới không giống ô nào đang có (FR-08, chỉ cảnh báo)
    created_at: datetime


# ---------- Đọc ----------


def _get_student(db: Session, student_id: int) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("Không tìm thấy sinh viên.")
    return student


def check_slot(slot: int) -> None:
    if not 1 <= slot <= config.TEMPLATE_SLOTS:
        raise ServiceError(f"Ô ảnh mẫu phải từ 1 đến {config.TEMPLATE_SLOTS}.")


def _active_by_slot(db: Session, student_id: int) -> dict[int, FaceTemplate]:
    query = select(FaceTemplate).where(
        FaceTemplate.student_id == student_id, FaceTemplate.is_active.is_(True)
    )
    return {template.slot: template for template in db.scalars(query)}


def active_embeddings(db: Session, student_id: int) -> dict[int, np.ndarray]:
    """Vector của các ô đang có ảnh, theo số ô."""
    return {
        slot: blob_to_embedding(template.embedding)
        for slot, template in sorted(_active_by_slot(db, student_id).items())
    }


def get_student_slots(db: Session, student_id: int) -> list[SlotView]:
    """3 ô ảnh mẫu của sinh viên, kể cả ô trống (FR-06)."""
    _get_student(db, student_id)
    active = _active_by_slot(db, student_id)
    pending = set(
        db.scalars(
            select(TemplateRequest.slot).where(
                TemplateRequest.student_id == student_id, TemplateRequest.status == "pending"
            )
        )
    )
    return [
        SlotView(
            slot=slot,
            image_key=active[slot].image_key if slot in active else None,
            source=active[slot].source if slot in active else None,
            has_pending_request=slot in pending,
        )
        for slot in range(1, config.TEMPLATE_SLOTS + 1)
    ]


def list_photo_faces(db: Session, photo_id: int) -> list[FaceCandidate]:
    """Các mặt đã đánh số của một ảnh buổi học, theo lần chạy đang dùng của buổi."""
    photo = db.get(Photo, photo_id)
    if photo is None or photo.deleted_at is not None:
        raise ServiceError("Ảnh không còn trong buổi.")
    session = db.get(AttendanceSession, photo.session_id)
    assert session is not None
    labels = {
        student.id: student_label(student)
        for student in db.scalars(select(Student).where(Student.class_id == session.class_id))
    }
    query = (
        select(DetectedFace)
        .where(DetectedFace.photo_id == photo_id, DetectedFace.run_id == session.current_run_id)
        .order_by(DetectedFace.face_no)
    )
    return [
        FaceCandidate(
            face_id=face.id,
            face_no=face.face_no,
            crop_key=face.crop_key,
            student_id=face.student_id,
            label=labels.get(face.student_id or 0, "chưa xác định"),
            embedding=blob_to_embedding(face.embedding),
        )
        for face in db.scalars(query)
    ]


def score_faces(
    db: Session, student_id: int, faces: Sequence[FaceCandidate | UploadedFace]
) -> dict[int, float]:
    """Độ giống của từng mặt (theo số mặt) với ảnh mẫu đang có của sinh viên, lấy ô giống nhất.

    Giúp admin gán đúng người (FR-05); trả về rỗng nếu sinh viên chưa có ô nào để so.
    """
    slot_vectors = active_embeddings(db, student_id)
    if not slot_vectors or not faces:
        return {}
    scores = matching.cosine_similarity(
        np.stack([face.embedding for face in faces]), np.stack(list(slot_vectors.values()))
    )
    return {face.face_no: float(row.max()) for face, row in zip(faces, scores, strict=True)}


# ---------- Thay ô ----------


def replace_slot(
    db: Session,
    student_id: int,
    slot: int,
    embedding: np.ndarray,
    image_key: str,
    source: str,
    reason: str,
) -> FaceTemplate:
    """Thay ô: bản cũ giữ lại với is_active = False, ghi lịch sử (FR-17); chưa commit."""
    old = _active_by_slot(db, student_id).get(slot)
    if old is not None:
        old.is_active = False
        # Flush trước khi thêm bản mới: index duy nhất (student_id, slot) khi is_active.
        db.flush()
    template = FaceTemplate(
        student_id=student_id,
        slot=slot,
        embedding=embedding_to_blob(embedding),
        image_key=image_key,
        source=source,
    )
    db.add(template)
    db.flush()
    old_value = (
        None
        if old is None
        else {"template_id": old.id, "image_key": old.image_key, "source": old.source}
    )
    new_value = {"template_id": template.id, "image_key": image_key, "source": source}
    db.add(
        ChangeLog(
            entity="face_template",
            entity_id=template.id,
            old_value=json.dumps(old_value) if old_value else None,
            new_value=json.dumps(new_value),
            reason=reason,
        )
    )
    return template


def clear_slot(db: Session, student_id: int, slot: int) -> None:
    """Xóa ảnh trong một ô (gán nhầm người, ảnh xấu): ô trở về trống, các ô khác giữ nguyên.

    Bản cũ chuyển is_active = False và vẫn giữ trong lịch sử như khi thay ô (FR-17);
    kết quả các buổi đã điểm danh không bị tính lại.
    """
    check_slot(slot)
    _get_student(db, student_id)
    old = _active_by_slot(db, student_id).get(slot)
    if old is None:
        raise ServiceError(f"Ô {slot} chưa có ảnh.")
    old.is_active = False
    db.add(
        ChangeLog(
            entity="face_template",
            entity_id=old.id,
            old_value=json.dumps(
                {"template_id": old.id, "image_key": old.image_key, "source": old.source}
            ),
            new_value=None,
            reason=f"Xóa ảnh ô {slot}",
        )
    )
    db.commit()


def assign_detected_face(db: Session, face_id: int, student_id: int, slot: int) -> FaceTemplate:
    """Admin lấy một mặt trong ảnh buổi học làm ảnh mẫu, thay ô trực tiếp (FR-05)."""
    check_slot(slot)
    face = db.get(DetectedFace, face_id)
    if face is None:
        raise ServiceError("Không tìm thấy mặt này.")
    photo = db.get(Photo, face.photo_id)
    assert photo is not None
    session = db.get(AttendanceSession, photo.session_id)
    assert session is not None
    if _get_student(db, student_id).class_id != session.class_id:
        raise ServiceError("Sinh viên không thuộc lớp của ảnh này.")
    template = replace_slot(
        db,
        student_id,
        slot,
        blob_to_embedding(face.embedding),
        face.crop_key,
        "class_photo",
        f"Lấy mặt số {face.face_no} buổi {session.session_date:%d/%m/%Y}",
    )
    db.commit()
    return template


def detect_uploaded_faces(engine: "FaceEngine", data: bytes) -> list[UploadedFace]:
    """Phát hiện mặt trong ảnh admin upload để lấp ô (FR-05); chưa lưu file hay CSDL."""
    try:
        image = imaging.decode_image(data)
    except ValueError as error:
        raise ServiceError("Không đọc được ảnh.") from error
    faces = sorted(engine.detect(image), key=lambda face: (face.bbox[0], face.bbox[1]))
    return [
        UploadedFace(
            face_no=index,
            embedding=face.embedding,
            crop_jpeg=imaging.encode_jpeg(
                imaging.crop_face(image, face.bbox, config.FACE_CROP_MARGIN), config.JPEG_QUALITY
            ),
        )
        for index, face in enumerate(faces, start=1)
    ]


def assign_uploaded_face(
    db: Session, face: UploadedFace, student_id: int, slot: int
) -> FaceTemplate:
    """Lưu ảnh mặt đã cắt và thay ô trực tiếp (FR-05, nguồn ảnh upload mới)."""
    check_slot(slot)
    _get_student(db, student_id)
    key = storage.new_key("templates")
    storage.save(key, face.crop_jpeg)
    try:
        template = replace_slot(
            db, student_id, slot, face.embedding, key, "class_photo", "Lấy từ ảnh upload"
        )
        db.commit()
    except BaseException:
        db.rollback()
        storage.delete(key)
        raise
    return template


# ---------- Yêu cầu của sinh viên ----------


def submit_request(
    db: Session, engine: "FaceEngine", student_id: int, slot: int, data: bytes
) -> TemplateRequest:
    """Sinh viên gửi ảnh cho một ô; ảnh phải có đúng 1 mặt; yêu cầu cũ đang chờ bị thay (FR-07)."""
    check_slot(slot)
    _get_student(db, student_id)
    try:
        image = imaging.decode_image(data)
    except ValueError as error:
        raise ServiceError("Không đọc được ảnh.") from error
    faces = engine.detect(image, det_size=config.TEMPLATE_DET_SIZE)
    if len(faces) != 1:
        raise ServiceError(
            f"Ảnh phải có đúng 1 khuôn mặt (ảnh này có {len(faces)}). "
            "Hãy chụp lại rõ mặt, chỉ một mình bạn."
        )
    face = faces[0]
    key = storage.new_key("requests")
    storage.save(
        key,
        imaging.encode_jpeg(
            imaging.crop_face(image, face.bbox, config.FACE_CROP_MARGIN), config.JPEG_QUALITY
        ),
    )
    try:
        for old in db.scalars(
            select(TemplateRequest).where(
                TemplateRequest.student_id == student_id,
                TemplateRequest.slot == slot,
                TemplateRequest.status == "pending",
            )
        ):
            old.status = "superseded"
            old.reviewed_at = datetime.now()
        # Flush trước khi thêm: index duy nhất (student_id, slot) khi status = pending.
        db.flush()
        request = TemplateRequest(
            student_id=student_id,
            slot=slot,
            image_key=key,
            embedding=embedding_to_blob(face.embedding),
        )
        db.add(request)
        db.commit()
    except BaseException:
        db.rollback()
        storage.delete(key)
        raise
    return request


def list_pending_requests(db: Session, class_id: int) -> list[RequestView]:
    """Yêu cầu đang chờ của lớp, kèm ảnh hiện tại của ô và độ giống với các ô đang có (FR-08)."""
    query = (
        select(TemplateRequest, Student)
        .join(Student, Student.id == TemplateRequest.student_id)
        .where(Student.class_id == class_id, TemplateRequest.status == "pending")
        .order_by(TemplateRequest.created_at, TemplateRequest.id)
    )
    views: list[RequestView] = []
    for request, student in db.execute(query):
        active = _active_by_slot(db, student.id)
        new_vector = blob_to_embedding(request.embedding)[None, :]
        similarities = [
            SlotSimilarity(
                slot=slot,
                similarity=float(
                    matching.cosine_similarity(
                        new_vector, blob_to_embedding(template.embedding)[None, :]
                    )[0, 0]
                ),
            )
            for slot, template in sorted(active.items())
        ]
        current = active.get(request.slot)
        views.append(
            RequestView(
                request_id=request.id,
                student_id=student.id,
                student_label=student_label(student),
                slot=request.slot,
                image_key=request.image_key,
                current_image_key=current.image_key if current else None,
                similarities=similarities,
                low_similarity=bool(similarities)
                and max(item.similarity for item in similarities) < config.TEMPLATE_SIMILARITY_WARN,
                created_at=request.created_at,
            )
        )
    return views


def _get_pending(db: Session, request_id: int) -> TemplateRequest:
    request = db.get(TemplateRequest, request_id)
    if request is None or request.status != "pending":
        raise ServiceError("Yêu cầu không còn chờ duyệt.")
    return request


def approve_request(db: Session, request_id: int) -> FaceTemplate:
    """Duyệt: thay ô bằng ảnh mới, ảnh cũ vẫn giữ trong lịch sử (FR-08)."""
    request = _get_pending(db, request_id)
    template = replace_slot(
        db,
        request.student_id,
        request.slot,
        blob_to_embedding(request.embedding),
        request.image_key,
        "student_request",
        "Duyệt yêu cầu của sinh viên",
    )
    request.status = "approved"
    request.reviewed_at = datetime.now()
    db.commit()
    return template


def reject_request(db: Session, request_id: int) -> None:
    """Từ chối: giữ nguyên ô (FR-08)."""
    request = _get_pending(db, request_id)
    request.status = "rejected"
    request.reviewed_at = datetime.now()
    db.commit()
