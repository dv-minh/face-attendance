"""Mọi ngưỡng, tham số và đường dẫn của app.

Ba ngưỡng là giá trị khởi đầu cho ArcFace (cosine trên vector đã chuẩn hóa),
sẽ hiệu chỉnh trên bộ ảnh thử ở Phase 6 (xem docs/recognition.md).
"""

from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
DB_PATH: Path = DATA_DIR / "attendance.db"
IMAGES_DIR: Path = DATA_DIR / "images"

# Nhận diện
MODEL_NAME: str = "buffalo_l"
DET_SIZE: int = 1280
EMBEDDING_DIM: int = 512

# Ba ngưỡng cosine
MATCH_THRESHOLD: float = 0.45
TEMPLATE_SIMILARITY_WARN: float = 0.35
GROUP_THRESHOLD: float = 0.50

# Ảnh mẫu
TEMPLATE_SLOTS: int = 3

# Ảnh lưu trữ và hiển thị
JPEG_QUALITY: int = 90
DISPLAY_MAX_SIDE: int = 1280
FACE_CROP_MARGIN: float = 0.25

# SQLite
SQLITE_BUSY_TIMEOUT_MS: int = 5000
