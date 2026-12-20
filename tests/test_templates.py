"""Luồng ảnh mẫu: lấp ô từ ảnh lớp, yêu cầu của sinh viên, duyệt (FR-04 → FR-08, FR-17)."""

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.db.models import ChangeLog, FaceTemplate, Student, TemplateRequest
from core.services import ServiceError, attendance, classes, templates
from tests.conftest import FakeEngine, add_template, near

Vector = Callable[[], np.ndarray]


@pytest.fixture
def setup(db: Session) -> tuple[int, Student, Student]:
    class_ = classes.create_class(db, "Thị giác máy tính", "CS401", "HK1 2026-2027")
    an = classes.add_student(db, class_.id, "SV01", "An")
    binh = classes.add_student(db, class_.id, "SV02", "Bình")
    return class_.id, an, binh


def active_templates(db: Session, student: Student) -> list[FaceTemplate]:
    query = select(FaceTemplate).where(
        FaceTemplate.student_id == student.id, FaceTemplate.is_active.is_(True)
    )
    return list(db.scalars(query))


def test_assign_face_from_class_photo_enables_recognition(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
) -> None:
    class_id, an, binh = setup
    an_face, binh_face = random_vector(), random_vector()
    # Buổi đầu chưa ai có ảnh mẫu: cả hai mặt đều chưa xác định.
    engine.push(an_face, binh_face)
    first = attendance.add_photos(db, engine, class_id, date(2026, 9, 7), [photo_bytes])
    photo = attendance.get_session_result(db, first.id).photos[0]
    faces = templates.list_photo_faces(db, photo.photo_id)
    assert [f.face_no for f in faces] == [1, 2]
    assert all(f.student_id is None for f in faces)

    templates.assign_detected_face(db, faces[0].face_id, an.id, slot=1)
    templates.assign_detected_face(db, faces[1].face_id, binh.id, slot=1)

    slots = templates.get_student_slots(db, an.id)
    assert [s.image_key is not None for s in slots] == [True, False, False]
    # Buổi sau dùng ảnh mẫu mới để nhận ra cả hai.
    engine.push(near(an_face, rng), near(binh_face, rng))
    second = attendance.add_photos(db, engine, class_id, date(2026, 9, 14), [photo_bytes])
    result = attendance.get_session_result(db, second.id)
    assert [s.label for s in result.present] == ["SV01 – An", "SV02 – Bình"]


def test_score_faces_uses_closest_slot_and_is_empty_without_templates(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
) -> None:
    class_id, an, binh = setup
    an_face, binh_face = random_vector(), random_vector()
    engine.push(an_face, binh_face)
    session = attendance.add_photos(db, engine, class_id, date(2026, 9, 7), [photo_bytes])
    photo = attendance.get_session_result(db, session.id).photos[0]
    faces = templates.list_photo_faces(db, photo.photo_id)

    # Chưa có ảnh mẫu thì không có gì để so.
    assert templates.score_faces(db, an.id, faces) == {}

    templates.assign_detected_face(db, faces[0].face_id, an.id, slot=1)
    other_slot = random_vector()
    add_template(db, an.id, other_slot, slot=2)
    scores = templates.score_faces(db, an.id, faces)
    assert scores[1] == pytest.approx(1.0, abs=1e-4)
    assert scores[2] < 0.5

    # Mặt upload mới (cùng người) cũng được chấm theo ô giống nhất, không cần vào CSDL.
    uploaded = templates.UploadedFace(face_no=1, embedding=near(an_face, rng), crop_jpeg=b"")
    assert templates.score_faces(db, an.id, [uploaded])[1] > 0.8


def test_replacing_a_slot_keeps_old_template_and_logs_change(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    random_vector: Vector,
) -> None:
    class_id, an, _ = setup
    engine.push(random_vector(), random_vector())
    session = attendance.add_photos(db, engine, class_id, date(2026, 9, 7), [photo_bytes])
    photo = attendance.get_session_result(db, session.id).photos[0]
    first, second = templates.list_photo_faces(db, photo.photo_id)

    old = templates.assign_detected_face(db, first.face_id, an.id, slot=2)
    new = templates.assign_detected_face(db, second.face_id, an.id, slot=2)

    assert [t.id for t in active_templates(db, an)] == [new.id]
    db.refresh(old)
    assert old.is_active is False
    entry = db.scalars(select(ChangeLog).where(ChangeLog.entity_id == new.id)).one()
    assert entry.entity == "face_template"
    assert json.loads(entry.old_value or "{}")["template_id"] == old.id


def test_clear_slot_empties_only_that_slot_and_logs_change(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    random_vector: Vector,
) -> None:
    class_id, an, _ = setup
    engine.push(random_vector(), random_vector())
    session = attendance.add_photos(db, engine, class_id, date(2026, 9, 7), [photo_bytes])
    photo = attendance.get_session_result(db, session.id).photos[0]
    first, second = templates.list_photo_faces(db, photo.photo_id)
    wrong = templates.assign_detected_face(db, first.face_id, an.id, slot=1)
    templates.assign_detected_face(db, second.face_id, an.id, slot=2)

    templates.clear_slot(db, an.id, slot=1)

    slots = templates.get_student_slots(db, an.id)
    assert [s.image_key is not None for s in slots] == [False, True, False]
    assert set(templates.active_embeddings(db, an.id)) == {2}
    db.refresh(wrong)
    assert wrong.is_active is False  # bản cũ vẫn nằm trong lịch sử
    entry = db.scalars(
        select(ChangeLog).where(ChangeLog.entity_id == wrong.id, ChangeLog.new_value.is_(None))
    ).one()
    assert json.loads(entry.old_value or "{}")["template_id"] == wrong.id
    # Ô đã xóa lấp lại được như ô trống.
    templates.assign_detected_face(db, first.face_id, an.id, slot=1)
    assert len(active_templates(db, an)) == 2


def test_clear_empty_slot_is_rejected(db: Session, setup: tuple[int, Student, Student]) -> None:
    _, an, _ = setup
    with pytest.raises(ServiceError):
        templates.clear_slot(db, an.id, slot=3)
    with pytest.raises(ServiceError):
        templates.clear_slot(db, an.id, slot=4)


def test_assign_rejects_student_of_another_class(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    random_vector: Vector,
) -> None:
    class_id, _, _ = setup
    other = classes.create_class(db, "Lớp khác", "CS999", "HK1")
    stranger = classes.add_student(db, other.id, "SV99", "Người lớp khác")
    engine.push(random_vector())
    session = attendance.add_photos(db, engine, class_id, date(2026, 9, 7), [photo_bytes])
    photo = attendance.get_session_result(db, session.id).photos[0]
    face = templates.list_photo_faces(db, photo.photo_id)[0]

    with pytest.raises(ServiceError):
        templates.assign_detected_face(db, face.face_id, stranger.id, slot=1)
    with pytest.raises(ServiceError):
        templates.assign_detected_face(db, face.face_id, stranger.id, slot=4)


def test_assign_uploaded_face_saves_crop(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    random_vector: Vector,
    images_dir: Path,
) -> None:
    _, an, _ = setup
    engine.push(random_vector(), random_vector())
    faces = templates.detect_uploaded_faces(engine, photo_bytes)
    assert [f.face_no for f in faces] == [1, 2]
    assert not list(images_dir.rglob("*.jpg"))  # chưa gán thì chưa lưu gì

    templates.assign_uploaded_face(db, faces[1], an.id, slot=3)

    slot = templates.get_student_slots(db, an.id)[2]
    assert slot.image_key is not None and slot.source == "class_photo"
    assert (images_dir / slot.image_key).is_file()


@pytest.mark.parametrize("face_count", [0, 2])
def test_request_must_have_exactly_one_face(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    random_vector: Vector,
    images_dir: Path,
    face_count: int,
) -> None:
    _, an, _ = setup
    engine.push(*[random_vector() for _ in range(face_count)])

    with pytest.raises(ServiceError):
        templates.submit_request(db, engine, an.id, 1, photo_bytes)

    assert db.scalar(select(func.count()).select_from(TemplateRequest)) == 0
    assert not list(images_dir.rglob("*.jpg"))


def test_new_request_supersedes_pending_one_for_same_slot(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    random_vector: Vector,
) -> None:
    class_id, an, _ = setup
    engine.push(random_vector())
    first = templates.submit_request(db, engine, an.id, 1, photo_bytes)
    engine.push(random_vector())
    second = templates.submit_request(db, engine, an.id, 1, photo_bytes)
    engine.push(random_vector())
    templates.submit_request(db, engine, an.id, 2, photo_bytes)

    db.refresh(first)
    assert first.status == "superseded"
    pending = templates.list_pending_requests(db, class_id)
    assert [(r.request_id, r.slot) for r in pending][0] == (second.id, 1)
    assert len(pending) == 2
    assert templates.get_student_slots(db, an.id)[0].has_pending_request


def test_approve_replaces_slot_and_reject_keeps_it(
    db: Session,
    engine: FakeEngine,
    setup: tuple[int, Student, Student],
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
) -> None:
    class_id, an, _ = setup
    an_face = random_vector()
    engine.push(an_face)
    templates.approve_request(db, templates.submit_request(db, engine, an.id, 1, photo_bytes).id)
    original_key = templates.get_student_slots(db, an.id)[0].image_key

    # Ảnh mới của chính An: giống ô 1, không cảnh báo.
    engine.push(near(an_face, rng))
    same = templates.submit_request(db, engine, an.id, 2, photo_bytes)
    # Ảnh của người khác gửi vào ô 1: độ giống thấp, có cảnh báo.
    engine.push(random_vector())
    other = templates.submit_request(db, engine, an.id, 1, photo_bytes)
    views = {view.request_id: view for view in templates.list_pending_requests(db, class_id)}
    assert not views[same.id].low_similarity
    assert views[other.id].low_similarity
    assert views[other.id].current_image_key == original_key

    templates.reject_request(db, other.id)
    approved = templates.approve_request(db, same.id)

    slots = templates.get_student_slots(db, an.id)
    assert slots[0].image_key == original_key
    assert slots[1].image_key == approved.image_key and slots[1].source == "student_request"
    db.refresh(other)
    assert other.status == "rejected"
    with pytest.raises(ServiceError):
        templates.approve_request(db, other.id)
