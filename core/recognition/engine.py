"""Bọc InsightFace: ảnh BGR → danh sách mặt (bbox, vector 512D đã chuẩn hóa)."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from insightface.app import FaceAnalysis

from core.recognition.imaging import BBox


@dataclass(frozen=True)
class DetectedFace:
    bbox: BBox
    embedding: np.ndarray
    det_score: float


class FaceEngine:
    """Nạp model một lần (tầng giao diện giữ qua st.cache_resource) rồi dùng lại."""

    def __init__(self, model_name: str, model_root: Path, det_size: int) -> None:
        self.det_size = det_size
        self._app = FaceAnalysis(
            name=model_name,
            root=str(model_root),
            providers=["CPUExecutionProvider"],
            allowed_modules=["detection", "recognition"],
        )
        self._app.prepare(ctx_id=-1, det_size=(det_size, det_size))

    def detect(self, image: np.ndarray) -> list[DetectedFace]:
        height, width = image.shape[:2]
        faces: list[DetectedFace] = []
        for face in self._app.get(image):
            x1, y1, x2, y2 = (int(round(v)) for v in face.bbox)
            bbox = (max(0, x1), max(0, y1), min(width, x2), min(height, y2))
            embedding = np.asarray(face.normed_embedding, dtype=np.float32)
            det_score = float(face.det_score)
            faces.append(DetectedFace(bbox=bbox, embedding=embedding, det_score=det_score))
        return faces
