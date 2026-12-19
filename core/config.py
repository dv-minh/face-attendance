"""Cấu hình của app, đọc từ biến môi trường (file `.env` ở gốc dự án, xem `.env.example`).

Biến chưa đặt thì dùng giá trị mặc định bên dưới; riêng tài khoản admin không có mặc định.
Ba ngưỡng là cosine trên vector ArcFace đã chuẩn hóa; giá trị mặc định đã đo ở Phase 6
(xem docs/testing.md § Kết quả đo), đo lại khi có ảnh lớp thật.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR: Path = Path(__file__).resolve().parent.parent

# Biến đã có sẵn trong môi trường (ví dụ trên server) được ưu tiên hơn file .env.
load_dotenv(BASE_DIR / ".env", override=False)


def _env_str(name: str, default: str) -> str:
    return os.environ.get(name, "").strip() or default


def _env_int(name: str, default: int) -> int:
    value = _env_str(name, str(default))
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"Biến môi trường {name} phải là số nguyên, đang là {value!r}") from error


def _env_float(name: str, default: float) -> float:
    value = _env_str(name, str(default))
    try:
        return float(value)
    except ValueError as error:
        raise ValueError(f"Biến môi trường {name} phải là số thực, đang là {value!r}") from error


def _env_path(name: str, default: Path) -> Path:
    """Đường dẫn tương đối được tính từ gốc dự án."""
    path = Path(_env_str(name, str(default))).expanduser()
    return path if path.is_absolute() else BASE_DIR / path


# Đường dẫn
DATA_DIR: Path = _env_path("DATA_DIR", BASE_DIR / "data")
DB_PATH: Path = DATA_DIR / "attendance.db"
IMAGES_DIR: Path = DATA_DIR / "images"

# Tài khoản admin (FR-01); để trống thì trang đăng nhập báo chưa cấu hình.
ADMIN_USERNAME: str = _env_str("ADMIN_USERNAME", "")
ADMIN_PASSWORD: str = _env_str("ADMIN_PASSWORD", "")

# Nhận diện
MODEL_NAME: str = _env_str("MODEL_NAME", "buffalo_l")
MODEL_ROOT: Path = _env_path("MODEL_ROOT", Path.home() / ".insightface")
DET_SIZE: int = _env_int("DET_SIZE", 1280)
# Ảnh sinh viên tự chụp (1 mặt, chụp cận): det_size lớn làm sót mặt chiếm gần hết ảnh.
TEMPLATE_DET_SIZE: int = _env_int("TEMPLATE_DET_SIZE", 640)

# Ba ngưỡng cosine
MATCH_THRESHOLD: float = _env_float("MATCH_THRESHOLD", 0.45)
TEMPLATE_SIMILARITY_WARN: float = _env_float("TEMPLATE_SIMILARITY_WARN", 0.35)
GROUP_THRESHOLD: float = _env_float("GROUP_THRESHOLD", 0.50)

# Ảnh lưu trữ và hiển thị
JPEG_QUALITY: int = _env_int("JPEG_QUALITY", 90)
DISPLAY_MAX_SIDE: int = _env_int("DISPLAY_MAX_SIDE", 1280)
THUMBNAIL_MAX_SIDE: int = _env_int("THUMBNAIL_MAX_SIDE", 320)
FACE_CROP_MARGIN: float = _env_float("FACE_CROP_MARGIN", 0.25)

# SQLite
SQLITE_BUSY_TIMEOUT_MS: int = _env_int("SQLITE_BUSY_TIMEOUT_MS", 5000)

# Hằng số gắn với cấu trúc CSDL và model, không cấu hình qua môi trường:
# đổi giá trị sẽ làm sai dữ liệu đã lưu (BLOB 2048 byte, ràng buộc slot 1–3).
EMBEDDING_DIM: int = 512
TEMPLATE_SLOTS: int = 3
