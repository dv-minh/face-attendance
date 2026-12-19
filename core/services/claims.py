"""Khiếu nại vắng nhầm: sinh viên gửi, admin duyệt (FR-13 → FR-15, FR-17 phần khiếu nại).

Khiếu nại gắn với một mặt "chưa xác định" của lần chạy đang dùng, hoặc chỉ có ghi chú.
Duyệt thì trạng thái chuyển thành có mặt với nguồn claim, nên tính lại không ghi đè.
"""

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from core import config
from core.db.models import Attendance, AttendanceSession, Claim, DetectedFace, Photo, Student
from core.db.session import blob_to_embedding
from core.recognition import matching
from core.services import ServiceError, attendance, templates
from core.services.classes import student_label

STATUS_LABELS = {
    "pending": "đang chờ duyệt",
    "approved": "đã duyệt",
    "rejected": "bị từ chối",
    "cancelled": "đã hủy",
}


@dataclass(frozen=True)
class UnknownFace:
    """Mặt chưa xác định mà sinh viên có thể nhận là mình (FR-14)."""

    face_id: int
    face_no: int
    crop_key: str


@dataclass(frozen=True)
class StudentClaim:
    claim_id: int
    face_no: int | None
    note: str | None
    status: str
    reason: str | None
    created_at: datetime


@dataclass(frozen=True)
class ClaimView:
    """Một khiếu nại đang chờ, đủ thông tin để admin so mặt với ảnh mẫu (FR-15)."""

    claim_id: int
    session_id: int
    session_date: date
    student_id: int
    student_label: str
    face_no: int | None
    crop_key: str | None
    note: str | None
    slots: list[templates.SlotView]
    similarities: list[templates.SlotSimilarity]
    low_similarity: bool  # mặt không giống ảnh mẫu nào đang có (chỉ cảnh báo)
    other_claims: int  # số khiếu nại khác đang chờ vào cùng mặt
    created_at: datetime


def _get_session(db: Session, session_id: int) -> AttendanceSession:
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise ServiceError("Không tìm thấy buổi học.")
    return session


def _get_student(db: Session, student_id: int, class_id: int) -> Student:
    student = db.get(Student, student_id)
    if student is None or student.class_id != class_id:
        raise ServiceError("Sinh viên không thuộc lớp của buổi này.")
    return student


def _faces_of_current_run(session: AttendanceSession) -> Select[tuple[DetectedFace]]:
    return (
        select(DetectedFace)
        .join(Photo, Photo.id == DetectedFace.photo_id)
        .where(DetectedFace.run_id == session.current_run_id, Photo.deleted_at.is_(None))
    )


# ---------- Sinh viên ----------


def list_unknown_faces(db: Session, session_id: int) -> list[UnknownFace]:
    """Các mặt chưa xác định trong các ảnh còn lại của buổi, theo số mặt."""
    session = _get_session(db, session_id)
    query = (
        _faces_of_current_run(session)
        .where(DetectedFace.student_id.is_(None))
        .order_by(DetectedFace.face_no)
    )
    return [UnknownFace(face.id, face.face_no, face.crop_key) for face in db.scalars(query)]


def list_student_claims(db: Session, session_id: int, student_id: int) -> list[StudentClaim]:
    """Các khiếu nại của sinh viên ở một buổi, mới nhất trước."""
    query = (
        select(Claim, DetectedFace.face_no)
        .outerjoin(DetectedFace, DetectedFace.id == Claim.detected_face_id)
        .where(Claim.session_id == session_id, Claim.student_id == student_id)
        .order_by(Claim.created_at.desc(), Claim.id.desc())
    )
    return [
        StudentClaim(
            claim_id=claim.id,
            face_no=face_no,
            note=claim.note,
            status=claim.status,
            reason=claim.reason,
            created_at=claim.created_at,
        )
        for claim, face_no in db.execute(query)
    ]


def submit_claim(
    db: Session, session_id: int, student_id: int, face_id: int | None, note: str
) -> Claim:
    """Sinh viên bị báo vắng gửi khiếu nại: chọn một mặt chưa xác định hoặc chỉ ghi chú (FR-14).

    Mỗi sinh viên chỉ có 1 khiếu nại đang chờ mỗi buổi; không giới hạn thời hạn.
    """
    session = _get_session(db, session_id)
    _get_student(db, student_id, session.class_id)
    note = note.strip()
    if face_id is None and not note:
        raise ServiceError("Hãy chọn số mặt của bạn, hoặc ghi chú nếu không thấy mặt mình.")

    row = db.scalar(
        select(Attendance).where(
            Attendance.session_id == session_id, Attendance.student_id == student_id
        )
    )
    if row is not None and row.status == "present":
        raise ServiceError("Bạn đã được tính có mặt ở buổi này, không cần khiếu nại.")
    pending = db.scalar(
        select(Claim.id).where(
            Claim.session_id == session_id,
            Claim.student_id == student_id,
            Claim.status == "pending",
        )
    )
    if pending is not None:
        raise ServiceError("Bạn đã có một khiếu nại đang chờ duyệt ở buổi này.")

    if face_id is not None:
        face = db.scalar(_faces_of_current_run(session).where(DetectedFace.id == face_id))
        if face is None:
            raise ServiceError("Mặt này không còn trong ảnh của buổi, hãy tải lại trang.")
        if face.student_id is not None:
            raise ServiceError("Mặt này đã được nhận ra là người khác, hãy chọn mặt khác.")

    claim = Claim(
        session_id=session_id, student_id=student_id, detected_face_id=face_id, note=note or None
    )
    db.add(claim)
    db.commit()
    return claim


# ---------- Admin ----------


def list_pending_claims(db: Session, class_id: int) -> list[ClaimView]:
    """Khiếu nại đang chờ của lớp, cũ nhất trước, kèm ảnh mẫu và độ giống để so (FR-15)."""
    query = (
        select(Claim, Student, AttendanceSession)
        .join(Student, Student.id == Claim.student_id)
        .join(AttendanceSession, AttendanceSession.id == Claim.session_id)
        .where(AttendanceSession.class_id == class_id, Claim.status == "pending")
        .order_by(Claim.created_at, Claim.id)
    )
    rows = db.execute(query).all()
    face_ids = [claim.detected_face_id for claim, _, _ in rows if claim.detected_face_id]
    faces = {
        face.id: face
        for face in db.scalars(select(DetectedFace).where(DetectedFace.id.in_(face_ids)))
    }

    views: list[ClaimView] = []
    for claim, student, session in rows:
        face = faces.get(claim.detected_face_id or 0)
        similarities: list[templates.SlotSimilarity] = []
        if face is not None:
            slot_vectors = templates.active_embeddings(db, student.id)
            if slot_vectors:
                face_vector = blob_to_embedding(face.embedding)[None, :]
                slot_matrix = np.stack(list(slot_vectors.values()))
                scores = matching.cosine_similarity(face_vector, slot_matrix)[0]
                similarities = [
                    templates.SlotSimilarity(slot=slot, similarity=float(score))
                    for slot, score in zip(slot_vectors, scores, strict=True)
                ]
        views.append(
            ClaimView(
                claim_id=claim.id,
                session_id=session.id,
                session_date=session.session_date,
                student_id=student.id,
                student_label=student_label(student),
                face_no=face.face_no if face else None,
                crop_key=face.crop_key if face else None,
                note=claim.note,
                slots=templates.get_student_slots(db, student.id),
                similarities=similarities,
                low_similarity=bool(similarities)
                and max(item.similarity for item in similarities) < config.TEMPLATE_SIMILARITY_WARN,
                other_claims=sum(
                    1
                    for other, _, _ in rows
                    if face is not None
                    and other.id != claim.id
                    and other.detected_face_id == face.id
                ),
                created_at=claim.created_at,
            )
        )
    return views


def _get_pending(db: Session, claim_id: int) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None or claim.status != "pending":
        raise ServiceError("Khiếu nại không còn chờ duyệt.")
    return claim


def approve_claim(db: Session, claim_id: int, template_slot: int | None = None) -> None:
    """Duyệt: buổi đó chuyển thành có mặt (nguồn claim), các khiếu nại khác vào cùng mặt bị từ chối.

    Có `template_slot` thì dùng mặt của khiếu nại làm ảnh mẫu, thay ô đó (FR-15, FR-17).
    """
    claim = _get_pending(db, claim_id)
    face = db.get(DetectedFace, claim.detected_face_id) if claim.detected_face_id else None
    if template_slot is not None:
        if face is None:
            raise ServiceError("Khiếu nại chỉ có ghi chú, không có mặt để dùng làm ảnh mẫu.")
        templates.check_slot(template_slot)
    session = _get_session(db, claim.session_id)
    student = _get_student(db, claim.student_id, session.class_id)

    attendance.change_status(
        db,
        session.id,
        student.id,
        "present",
        "claim",
        "Duyệt khiếu nại" + (f" (mặt số {face.face_no})" if face else ""),
    )
    now = datetime.now()
    claim.status = "approved"
    claim.reviewed_at = now
    if face is not None:
        others = db.scalars(
            select(Claim).where(
                Claim.detected_face_id == face.id, Claim.status == "pending", Claim.id != claim.id
            )
        )
        for other in others:
            other.status = "rejected"
            other.reason = f"Mặt số {face.face_no} đã được xác nhận là {student_label(student)}."
            other.reviewed_at = now
        if template_slot is not None:
            templates.replace_slot(
                db,
                student.id,
                template_slot,
                blob_to_embedding(face.embedding),
                face.crop_key,
                "claim",
                f"Duyệt khiếu nại mặt số {face.face_no} buổi {session.session_date:%d/%m/%Y}",
            )
    db.commit()


def reject_claim(db: Session, claim_id: int, reason: str) -> None:
    """Từ chối: giữ nguyên trạng thái điểm danh; lý do hiện cho sinh viên xem."""
    claim = _get_pending(db, claim_id)
    claim.status = "rejected"
    claim.reason = reason.strip() or None
    claim.reviewed_at = datetime.now()
    db.commit()
