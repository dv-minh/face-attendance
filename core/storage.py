"""Nơi duy nhất đọc, ghi, xóa file ảnh.

CSDL chỉ lưu key tương đối (dạng "photos/abc.jpg"); đổi sang S3 hoặc MinIO chỉ cần sửa file này.
"""

import uuid
from pathlib import Path, PurePosixPath

from core import config


def _resolve(key: str) -> Path:
    """Đổi key tương đối thành đường dẫn thật, không cho thoát khỏi thư mục ảnh."""
    relative = PurePosixPath(key)
    if not key or relative.is_absolute() or ".." in relative.parts or "\\" in key:
        raise ValueError(f"Key ảnh không hợp lệ: {key!r}")
    return config.IMAGES_DIR.joinpath(*relative.parts)


def new_key(folder: str, ext: str = ".jpg") -> str:
    """Sinh key mới, không trùng, trong thư mục con `folder`."""
    return f"{folder}/{uuid.uuid4().hex}{ext}"


def save(key: str, data: bytes) -> None:
    path = _resolve(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def read(key: str) -> bytes:
    return _resolve(key).read_bytes()


def exists(key: str) -> bool:
    return _resolve(key).is_file()


def delete(key: str) -> None:
    _resolve(key).unlink(missing_ok=True)
