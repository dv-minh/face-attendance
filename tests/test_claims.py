"""Luồng khiếu nại: gửi, duyệt, từ chối, dùng làm ảnh mẫu (FR-14, FR-15, FR-17)."""

from collections.abc import Callable
from datetime import date

import numpy as np
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.db.models import Attendance, ChangeLog, Claim, FaceTemplate, Student
from core.services import ServiceError, attendance, claims, classes
from tests.conftest import FakeEngine, add_template, near

DAY = date(2026, 9, 14)
Vector = Callable[[], np.ndarray]


@pytest.fixture
def setup(
    db: Session,
    engine: FakeEngine,
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
) -> tuple[int, dict[str, Student], dict[int, int]]:
    """Buổi có 3 mặt: số 1 là An (đã nhận ra), số 2 là Chi và số 3 là người lạ (chưa xác định).

    Trả về id buổi, các sinh viên và bảng số mặt → id mặt.
    """
    class_ = classes.create_class(db, "Thị giác máy tính", "CS401", "HK1 2026-2027")
    students = {
        name: classes.add_student(db, class_.id, code, name)
        for code, name in [("SV01", "An"), ("SV02", "Bình"), ("SV03", "Chi")]
    }
    an_face, chi_face = random_vector(), random_vector()
    add_template(db, students["An"].id, an_face)
    add_template(db, students["Chi"].id, near(chi_face, rng), slot=2)
    # Ảnh mẫu ô 2 của Chi chưa đủ để nhận ra trong buổi: cho mặt Chi lệch nhiều.
    engine.push(near(an_face, rng), near(chi_face, rng, noise=3.0), random_vector())
    session = attendance.add_photos(db, engine, class_.id, DAY, [photo_bytes])
    faces = {face.face_no: face.face_id for face in claims.list_unknown_faces(db, session.id)}
    return session.id, students, faces


def status_of(db: Session, session_id: int, student: Student) -> tuple[str, str]:
    row = db.scalar(
        select(Attendance).where(
            Attendance.session_id == session_id, Attendance.student_id == student.id
        )
    )
    assert row is not None
    return row.status, row.source


def test_student_can_claim_only_unknown_faces_once_per_session(db: Session, setup: tuple) -> None:
    session_id, students, faces = setup
    assert sorted(faces) == [2, 3]
    chi = students["Chi"].id

    with pytest.raises(ServiceError, match="ghi chú"):
        claims.submit_claim(db, session_id, chi, None, "   ")
    with pytest.raises(ServiceError, match="có mặt"):
        claims.submit_claim(db, session_id, students["An"].id, faces[2], "")

    claims.submit_claim(db, session_id, chi, faces[2], "")
    with pytest.raises(ServiceError, match="đang chờ"):
        claims.submit_claim(db, session_id, chi, None, "Gửi lại")
    assert [c.status for c in claims.list_student_claims(db, session_id, chi)] == ["pending"]


def test_approve_marks_present_and_rejects_other_claims_on_same_face(
    db: Session, engine: FakeEngine, setup: tuple, photo_bytes: bytes
) -> None:
    session_id, students, faces = setup
    chi, binh = students["Chi"].id, students["Bình"].id
    chi_claim = claims.submit_claim(db, session_id, chi, faces[2], "")
    binh_claim = claims.submit_claim(db, session_id, binh, faces[2], "Em nghĩ là em")

    pending = claims.list_pending_claims(db, classes.list_classes(db)[0].id)
    assert [view.other_claims for view in pending] == [1, 1]
    assert [s.slot for s in pending[0].similarities] == [2]  # Chi chỉ có ô 2

    claims.approve_claim(db, chi_claim.id)

    assert status_of(db, session_id, students["Chi"]) == ("present", "claim")
    db.refresh(binh_claim)
    assert binh_claim.status == "rejected" and "SV03 – Chi" in (binh_claim.reason or "")
    entry = db.scalars(select(ChangeLog).order_by(ChangeLog.id.desc())).first()
    assert entry is not None
    assert entry.old_value == '{"status": "absent", "source": "auto"}'
    assert entry.new_value == '{"status": "present", "source": "claim"}'
    with pytest.raises(ServiceError, match="không còn chờ"):
        claims.approve_claim(db, chi_claim.id)

    # Thêm ảnh không có Chi: trạng thái do khiếu nại không bị tính lại ghi đè.
    engine.push()
    attendance.add_photos(db, engine, classes.list_classes(db)[0].id, DAY, [photo_bytes])
    assert status_of(db, session_id, students["Chi"]) == ("present", "claim")


def test_approve_can_use_face_as_template(db: Session, setup: tuple) -> None:
    session_id, students, faces = setup
    chi = students["Chi"].id
    claim = claims.submit_claim(db, session_id, chi, faces[2], "")

    claims.approve_claim(db, claim.id, template_slot=2)

    active = db.scalars(
        select(FaceTemplate).where(FaceTemplate.student_id == chi, FaceTemplate.is_active)
    ).all()
    assert [(t.slot, t.source) for t in active] == [(2, "claim")]
    assert db.scalar(select(ChangeLog).where(ChangeLog.entity == "face_template")) is not None


def test_note_only_claim_changes_status_but_cannot_become_template(
    db: Session, setup: tuple
) -> None:
    session_id, students, _ = setup
    binh = students["Bình"]
    claim = claims.submit_claim(db, session_id, binh.id, None, "Em ngồi bàn cuối, bị che")

    with pytest.raises(ServiceError, match="ghi chú"):
        claims.approve_claim(db, claim.id, template_slot=1)
    claims.approve_claim(db, claim.id)

    assert status_of(db, session_id, binh) == ("present", "claim")


def test_reject_keeps_status_and_allows_new_claim(db: Session, setup: tuple) -> None:
    session_id, students, faces = setup
    chi = students["Chi"]
    claim = claims.submit_claim(db, session_id, chi.id, faces[3], "")

    claims.reject_claim(db, claim.id, "Không phải bạn")

    assert status_of(db, session_id, chi) == ("absent", "auto")
    db.refresh(claim)
    assert (claim.status, claim.reason) == ("rejected", "Không phải bạn")
    claims.submit_claim(db, session_id, chi.id, faces[2], "")
    assert db.scalar(select(Claim).where(Claim.status == "pending")) is not None
