"""11 bảng của app (docs/data-model.md), tạo đủ ngay từ Phase 1 vì không có migration."""

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from core import config

TEMPLATE_SOURCES = ("class_photo", "student_request", "claim")
TEMPLATE_REQUEST_STATUSES = ("pending", "approved", "rejected", "superseded")
ATTENDANCE_STATUSES = ("present", "absent")
ATTENDANCE_SOURCES = ("auto", "claim", "manual")
CLAIM_STATUSES = ("pending", "approved", "rejected", "cancelled")
CHANGE_LOG_ENTITIES = ("attendance", "face_template")


def _one_of(column: str, values: tuple[str, ...], name: str) -> CheckConstraint:
    allowed = ", ".join(f"'{value}'" for value in values)
    return CheckConstraint(f"{column} IN ({allowed})", name=name)


def _valid_slot(name: str) -> CheckConstraint:
    return CheckConstraint(f"slot BETWEEN 1 AND {config.TEMPLATE_SLOTS}", name=name)


class Base(DeclarativeBase):
    pass


class Class(Base):
    __tablename__ = "classes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    course_code: Mapped[str] = mapped_column(String(50))
    semester: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("class_id", "student_code", name="uq_student_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    student_code: Mapped[str] = mapped_column(String(50))
    full_name: Mapped[str] = mapped_column(String(200))


class FaceTemplate(Base):
    __tablename__ = "face_templates"
    __table_args__ = (
        _valid_slot("ck_face_template_slot"),
        _one_of("source", TEMPLATE_SOURCES, "ck_face_template_source"),
        Index(
            "uq_active_face_template",
            "student_id",
            "slot",
            unique=True,
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    slot: Mapped[int]
    embedding: Mapped[bytes] = mapped_column(LargeBinary)
    image_key: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class TemplateRequest(Base):
    __tablename__ = "template_requests"
    __table_args__ = (
        _valid_slot("ck_template_request_slot"),
        _one_of("status", TEMPLATE_REQUEST_STATUSES, "ck_template_request_status"),
        Index(
            "uq_pending_template_request",
            "student_id",
            "slot",
            unique=True,
            sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    slot: Mapped[int]
    image_key: Mapped[str] = mapped_column(String(300))
    embedding: Mapped[bytes] = mapped_column(LargeBinary)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)


class AttendanceSession(Base):
    """Một buổi học (bảng `sessions`); đặt tên khác để không lẫn với Session của SQLAlchemy."""

    __tablename__ = "sessions"
    __table_args__ = (UniqueConstraint("class_id", "session_date", name="uq_session_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    session_date: Mapped[date] = mapped_column(Date)
    current_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("recognition_runs.id", use_alter=True, name="fk_session_current_run")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    image_key: Mapped[str] = mapped_column(String(300))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)


class RecognitionRun(Base):
    __tablename__ = "recognition_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    det_size: Mapped[int]
    match_threshold: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime)


class DetectedFace(Base):
    __tablename__ = "detected_faces"
    __table_args__ = (UniqueConstraint("run_id", "face_no", name="uq_face_no"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("recognition_runs.id"), index=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), index=True)
    face_no: Mapped[int]
    x1: Mapped[int]
    y1: Mapped[int]
    x2: Mapped[int]
    y2: Mapped[int]
    embedding: Mapped[bytes] = mapped_column(LargeBinary)
    crop_key: Mapped[str] = mapped_column(String(300))
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), index=True)
    score: Mapped[float | None]
    person_key: Mapped[str | None] = mapped_column(String(50))


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_attendance"),
        _one_of("status", ATTENDANCE_STATUSES, "ck_attendance_status"),
        _one_of("source", ATTENDANCE_SOURCES, "ck_attendance_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    status: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(10), default="auto")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (
        _one_of("status", CLAIM_STATUSES, "ck_claim_status"),
        Index(
            "uq_pending_claim",
            "session_id",
            "student_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    detected_face_id: Mapped[int | None] = mapped_column(ForeignKey("detected_faces.id"))
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)


class ChangeLog(Base):
    __tablename__ = "change_log"
    __table_args__ = (_one_of("entity", CHANGE_LOG_ENTITIES, "ck_change_log_entity"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    entity: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[int]
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
