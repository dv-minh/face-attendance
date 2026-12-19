"""Đọc ảnh (xoay theo EXIF), cắt mặt, thu nhỏ bản hiển thị, nén bản lưu trữ. Ảnh dạng BGR."""

import cv2
import numpy as np

BBox = tuple[int, int, int, int]


def decode_image(data: bytes) -> np.ndarray:
    """Giải mã bytes thành ảnh BGR đã xoay đúng chiều.

    IMREAD_COLOR tự áp cờ xoay EXIF; không dùng IMREAD_UNCHANGED vì cờ đó bỏ qua EXIF.
    """
    # imdecode báo cv2.error (không trả None) khi buffer rỗng nên chặn trước.
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        raise ValueError("Không đọc được ảnh")
    return image


def crop_face(image: np.ndarray, bbox: BBox, margin: float) -> np.ndarray:
    """Cắt mặt kèm lề `margin` (tỷ lệ theo kích thước khung), không vượt biên ảnh."""
    x1, y1, x2, y2 = bbox
    pad_x = int((x2 - x1) * margin)
    pad_y = int((y2 - y1) * margin)
    height, width = image.shape[:2]
    left, top = max(0, x1 - pad_x), max(0, y1 - pad_y)
    right, bottom = min(width, x2 + pad_x), min(height, y2 + pad_y)
    return image[top:bottom, left:right].copy()


def resize_for_display(image: np.ndarray, max_side: int) -> tuple[np.ndarray, float]:
    """Thu nhỏ để cạnh dài nhất ≤ max_side; trả về ảnh và tỷ lệ (để nhân bbox khi vẽ)."""
    height, width = image.shape[:2]
    scale = min(1.0, max_side / max(height, width))
    if scale == 1.0:
        return image, scale
    size = (round(width * scale), round(height * scale))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA), scale


def encode_jpeg(image: np.ndarray, quality: int) -> bytes:
    """Nén JPEG giữ nguyên độ phân giải; file lưu không còn cờ EXIF."""
    ok, buffer = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("Không nén được ảnh")
    return buffer.tobytes()


def bgr_to_rgb(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
