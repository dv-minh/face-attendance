"""Lớp học phần và sinh viên (FR-02, FR-03)."""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from core.db.models import (
    Attendance,
    Claim,
    Class,
    DetectedFace,
    FaceTemplate,
    Student,
    TemplateRequest,
)
from core.services import ServiceError


def student_label(student: Student) -> str:
    """Cách hiện một sinh viên ở mọi nơi: "mã số – họ tên"."""
    return f"{student.student_code} – {student.full_name}"


def _required(value: str, field: str) -> str:
    value = value.strip()
    if not value:
        raise ServiceError(f"{field} không được để trống.")
    return value


def list_classes(db: Session) -> list[Class]:
    return list(db.scalars(select(Class).order_by(Class.created_at.desc(), Class.id.desc())))


def get_class(db: Session, class_id: int) -> Class:
    class_ = db.get(Class, class_id)
    if class_ is None:
        raise ServiceError("Không tìm thấy lớp.")
    return class_


def create_class(db: Session, name: str, course_code: str, semester: str) -> Class:
    class_ = Class(
        name=_required(name, "Tên lớp"),
        course_code=_required(course_code, "Mã học phần"),
        semester=_required(semester, "Học kỳ"),
    )
    db.add(class_)
    db.commit()
    return class_


def update_class(db: Session, class_id: int, name: str, course_code: str, semester: str) -> Class:
    class_ = get_class(db, class_id)
    class_.name = _required(name, "Tên lớp")
    class_.course_code = _required(course_code, "Mã học phần")
    class_.semester = _required(semester, "Học kỳ")
    db.commit()
    return class_


def list_students(db: Session, class_id: int) -> list[Student]:
    query = select(Student).where(Student.class_id == class_id).order_by(Student.student_code)
    return list(db.scalars(query))


def _ensure_code_free(db: Session, class_id: int, code: str, exclude_id: int | None) -> None:
    query = select(Student.id).where(Student.class_id == class_id, Student.student_code == code)
    if exclude_id is not None:
        query = query.where(Student.id != exclude_id)
    if db.scalar(query) is not None:
        raise ServiceError(f"Mã số {code} đã có trong lớp.")


def add_student(db: Session, class_id: int, student_code: str, full_name: str) -> Student:
    get_class(db, class_id)
    code = _required(student_code, "Mã số")
    _ensure_code_free(db, class_id, code, exclude_id=None)
    name = _required(full_name, "Họ tên")
    student = Student(class_id=class_id, student_code=code, full_name=name)
    db.add(student)
    db.commit()
    return student


def update_student(db: Session, student_id: int, student_code: str, full_name: str) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("Không tìm thấy sinh viên.")
    code = _required(student_code, "Mã số")
    _ensure_code_free(db, student.class_id, code, exclude_id=student.id)
    student.student_code = code
    student.full_name = _required(full_name, "Họ tên")
    db.commit()
    return student


# Cột trỏ tới sinh viên: có dòng nào thì sinh viên đã có dữ liệu, không xóa được.
_LINKED_COLUMNS = (
    Attendance.student_id,
    DetectedFace.student_id,
    FaceTemplate.student_id,
    TemplateRequest.student_id,
    Claim.student_id,
)


def has_linked_data(db: Session, student_id: int) -> bool:
    """Sinh viên đã có điểm danh, mặt được gán, ảnh mẫu, yêu cầu hay khiếu nại nào chưa."""
    return any(db.scalar(select(exists().where(col == student_id))) for col in _LINKED_COLUMNS)


def linked_student_ids(db: Session, class_id: int) -> set[int]:
    """Các sinh viên trong lớp đã có dữ liệu liên kết (một lần truy vấn mỗi bảng)."""
    class_students = select(Student.id).where(Student.class_id == class_id)
    linked: set[int] = set()
    for col in _LINKED_COLUMNS:
        linked.update(db.scalars(select(col).where(col.in_(class_students)).distinct()))
    return linked


def delete_student(db: Session, student_id: int) -> None:
    """Chỉ để sửa nhập nhầm: sinh viên đã có dữ liệu thì giữ lại (nghỉ giữa kỳ vẫn tính vắng)."""
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("Không tìm thấy sinh viên.")
    if has_linked_data(db, student_id):
        raise ServiceError("Sinh viên đã có dữ liệu điểm danh nên không xóa được.")
    db.delete(student)
    db.commit()
