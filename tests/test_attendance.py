"""Luồng điểm danh: xử lý buổi, upload thêm, xóa ảnh, sửa tay (FR-09 → FR-12, FR-17, FR-18)."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.db.models import Attendance, AttendanceSession, ChangeLog, DetectedFace, Student
from core.services import ServiceError, attendance, claims, classes
from tests.conftest import FakeEngine, add_template, near

DAY = date(2026, 9, 7)
Vector = Callable[[], np.ndarray]


@pytest.fixture
def setup(db: Session, random_vector: Vector) -> tuple[int, dict[str, Student], dict]:
    """Lớp 3 sinh viên: An và Bình có ảnh mẫu, Chi chưa có ô nào."""
    class_ = classes.create_class(db, "Thị giác máy tính", "CS401", "HK1 2026-2027")
    students = {
        name: classes.add_student(db, class_.id, code, name)
        for code, name in [("SV01", "An"), ("SV02", "Bình"), ("SV03", "Chi")]
    }
    faces = {name: random_vector() for name in students}
    add_template(db, students["An"].id, faces["An"])
    add_template(db, students["Bình"].id, faces["Bình"])
    return class_.id, students, faces


def status_of(db: Session, student: Student) -> tuple[str, str]:
    row = db.scalar(select(Attendance).where(Attendance.student_id == student.id))
    assert row is not None
    return row.status, row.source


def test_process_session_marks_present_and_absent(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
    images_dir: Path,
) -> None:
    class_id, students, faces = setup
    # Mặt của Chi (chưa có ảnh mẫu) và một người lạ đều phải là "chưa xác định".
    engine.push(near(faces["An"], rng), faces["Chi"], random_vector())

    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    result = attendance.get_session_result(db, session.id)

    assert [s.label for s in result.present] == ["SV01 – An"]
    assert [s.label for s in result.absent] == ["SV02 – Bình", "SV03 – Chi"]
    assert (result.face_count, result.recognized_count, result.unknown_count) == (3, 1, 2)
    assert [f.face_no for f in result.photos[0].faces] == [1, 2, 3]
    assert status_of(db, students["Chi"]) == ("absent", "auto")
    # Ảnh gốc và 3 ảnh mặt cắt đã được lưu.
    assert len(list(images_dir.rglob("*.jpg"))) == 4


def test_one_student_is_never_matched_to_two_faces_in_a_photo(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
) -> None:
    class_id, _, faces = setup
    engine.push(near(faces["An"], rng, 0.2), near(faces["An"], rng, 0.6))

    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    result = attendance.get_session_result(db, session.id)

    labels = [face.label for face in result.photos[0].faces]
    assert labels.count("SV01 – An") == 1
    assert result.unknown_count == 1


def test_upload_more_photos_merges_into_same_session(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
) -> None:
    class_id, students, faces = setup
    stranger = random_vector()
    engine.push(near(faces["An"], rng), near(stranger, rng))
    first = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])

    # Upload thêm: An xuất hiện lại, Bình mới có mặt, người lạ chụp lại ở ảnh khác.
    engine.push(near(faces["An"], rng), near(faces["Bình"], rng), near(stranger, rng))
    second = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    result = attendance.get_session_result(db, first.id)

    assert second.id == first.id
    assert db.scalar(select(func.count()).select_from(AttendanceSession)) == 1
    face_numbers = [f.face_no for photo in result.photos for f in photo.faces]
    assert face_numbers == [1, 2, 3, 4, 5]
    # An và người lạ không bị đếm hai lần.
    assert (result.face_count, result.recognized_count, result.unknown_count) == (3, 2, 1)
    assert status_of(db, students["Bình"]) == ("present", "auto")
    log = db.scalars(select(ChangeLog).where(ChangeLog.entity == "attendance")).all()
    assert len(log) == 1 and '"present"' in (log[0].new_value or "")


def test_invalid_image_saves_nothing(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    images_dir: Path,
) -> None:
    class_id, _, _ = setup
    with pytest.raises(ServiceError):
        attendance.add_photos(db, engine, class_id, DAY, [photo_bytes, b"not an image"])

    assert db.scalar(select(func.count()).select_from(AttendanceSession)) == 0
    assert not images_dir.exists() or not list(images_dir.rglob("*"))


def test_failure_mid_processing_rolls_back_and_removes_files(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    images_dir: Path,
    random_vector: Vector,
) -> None:
    class_id, _, _ = setup
    engine.push(random_vector())  # chỉ đủ cho ảnh đầu, ảnh thứ hai làm engine lỗi

    with pytest.raises(IndexError):
        attendance.add_photos(db, engine, class_id, DAY, [photo_bytes, photo_bytes])

    assert db.scalar(select(func.count()).select_from(AttendanceSession)) == 0
    assert db.scalar(select(func.count()).select_from(DetectedFace)) == 0
    assert not list(images_dir.rglob("*.jpg"))


def test_delete_photo_recomputes_but_keeps_manual_status(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
) -> None:
    class_id, students, faces = setup
    engine.push(near(faces["An"], rng))
    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    engine.push(near(faces["Bình"], rng), near(faces["Chi"], rng))
    attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    attendance.set_manual_status(db, session.id, students["Chi"].id, "present", "Ngồi bàn đầu")

    kept_photo, wrong_photo = attendance.get_session_result(db, session.id).photos
    attendance.delete_photo(db, wrong_photo.photo_id)
    result = attendance.get_session_result(db, session.id)

    assert [p.photo_id for p in result.photos] == [kept_photo.photo_id]
    assert status_of(db, students["Bình"]) == ("absent", "auto")
    assert status_of(db, students["Chi"]) == ("present", "manual")
    assert [f.face_no for f in result.photos[0].faces] == [1]
    reasons = db.scalars(select(ChangeLog.reason)).all()
    assert "Xóa ảnh" in reasons and "Ngồi bàn đầu" in reasons


def test_delete_photo_cancels_pending_claims_but_keeps_approved_status(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    random_vector: Vector,
) -> None:
    class_id, students, _ = setup
    engine.push(random_vector())
    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    engine.push(random_vector())
    attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    first_face, second_face = claims.list_unknown_faces(db, session.id)
    approved = claims.submit_claim(db, session.id, students["Bình"].id, first_face.face_id, "")
    claims.approve_claim(db, approved.id)
    pending = claims.submit_claim(db, session.id, students["Chi"].id, second_face.face_id, "")
    note_only = claims.submit_claim(db, session.id, students["An"].id, None, "Em ngồi cuối")

    first_photo, second_photo = attendance.get_session_result(db, session.id).photos
    attendance.delete_photo(db, second_photo.photo_id)
    attendance.delete_photo(db, first_photo.photo_id)

    db.refresh(pending)
    db.refresh(note_only)
    assert pending.status == "cancelled" and "mặt số 2" in (pending.reason or "")
    assert note_only.status == "pending"
    assert status_of(db, students["Bình"]) == ("present", "claim")


def test_manual_status_is_not_overwritten_by_new_photos(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
) -> None:
    class_id, students, faces = setup
    engine.push(near(faces["An"], rng))
    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    attendance.set_manual_status(db, session.id, students["An"].id, "absent", "")

    engine.push(near(faces["An"], rng))
    attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])

    assert status_of(db, students["An"]) == ("absent", "manual")
    entry = db.scalars(select(ChangeLog).order_by(ChangeLog.id)).first()
    assert entry is not None and entry.old_value == '{"status": "present", "source": "auto"}'


def test_student_with_attendance_cannot_be_deleted(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
) -> None:
    class_id, students, _ = setup
    extra = classes.add_student(db, class_id, "SV04", "Dũng nhập nhầm")
    classes.delete_student(db, extra.id)

    engine.push()
    attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    with pytest.raises(ServiceError):
        classes.delete_student(db, students["Chi"].id)
    with pytest.raises(ServiceError):
        classes.add_student(db, class_id, "SV01", "Trùng mã")


# ---------- Chạy lại (FR-16) ----------


def test_rerun_shows_diff_and_changes_nothing_until_applied(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
    random_vector: Vector,
) -> None:
    class_id, students, faces = setup
    # Lần đầu: An nhận ra, Chi chưa có ảnh mẫu, Bình sửa tay thành có mặt.
    engine.push(near(faces["An"], rng), faces["Chi"])
    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    engine.push(random_vector())
    attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    attendance.set_manual_status(db, session.id, students["Bình"].id, "present", "")
    first_run = session.current_run_id
    _, extra_photo = attendance.get_session_result(db, session.id).photos
    attendance.delete_photo(db, extra_photo.photo_id)

    # Bổ sung ảnh mẫu cho Chi, rồi chạy lại: chỉ ảnh chưa xóa được phát hiện lại.
    add_template(db, students["Chi"].id, faces["Chi"])
    engine.push(near(faces["An"], rng), faces["Chi"])
    run_id = attendance.rerun_session(db, engine, session.id)
    diff = attendance.compare_run(db, run_id)

    assert engine.queue == []
    assert [(c.label, c.old_status, c.new_status) for c in diff.changes] == [
        ("SV03 – Chi", "absent", "present")
    ]
    assert [(c.label, c.source) for c in diff.kept] == [("SV02 – Bình", "manual")]
    assert (diff.old_recognized, diff.new_recognized) == (1, 2)
    # Chưa áp dụng: kết quả buổi không đổi.
    db.refresh(session)
    assert session.current_run_id == first_run
    assert status_of(db, students["Chi"]) == ("absent", "auto")

    attendance.apply_run(db, run_id)
    db.refresh(session)
    result = attendance.get_session_result(db, session.id)

    assert session.current_run_id == run_id
    assert status_of(db, students["Chi"]) == ("present", "auto")
    assert status_of(db, students["Bình"]) == ("present", "manual")
    assert [f.face_no for p in result.photos for f in p.faces] == [1, 2]
    assert "Áp dụng chạy lại" in db.scalars(select(ChangeLog.reason)).all()
    with pytest.raises(ServiceError):
        attendance.apply_run(db, run_id)


def test_rerun_cannot_be_applied_after_new_photos(
    db: Session,
    engine: FakeEngine,
    setup: tuple,
    photo_bytes: bytes,
    rng: np.random.Generator,
) -> None:
    class_id, students, faces = setup
    engine.push(near(faces["An"], rng))
    session = attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])
    engine.push()
    run_id = attendance.rerun_session(db, engine, session.id)

    # Upload thêm sau khi chạy lại: lần chạy lại thiếu ảnh mới nên không được áp dụng.
    engine.push(near(faces["Bình"], rng))
    attendance.add_photos(db, engine, class_id, DAY, [photo_bytes])

    with pytest.raises(ServiceError):
        attendance.apply_run(db, run_id)
    assert status_of(db, students["An"]) == ("present", "auto")
    assert status_of(db, students["Bình"]) == ("present", "auto")
