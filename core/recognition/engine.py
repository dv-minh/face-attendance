"""Bọc InsightFace: ảnh BGR → danh sách mặt (bbox, vector 512D đã chuẩn hóa)."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from insightface.app import FaceAnalysis
from insightface.app.common import Face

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

    def detect(self, image: np.ndarray, det_size: int | None = None) -> list[DetectedFace]:
        """Phát hiện và trích vector; `det_size` khác mặc định dùng cho ảnh chụp cận một mặt.

        SCRFD thu ảnh về det_size rồi mới tìm mặt: với 1280, mặt chiếm gần hết ảnh
        (ảnh sinh viên tự chụp) bị phóng quá cỡ khung neo lớn nhất và không được phát hiện.
        Gọi thẳng det_model với input_size riêng thay vì đổi cấu hình dùng chung, nên an toàn
        khi nhiều phiên dùng chung một engine.
        """
        size = det_size or self.det_size
        bboxes, kpss = self._app.det_model.detect(image, input_size=(size, size))
        recognizer = self._app.models["recognition"]
        height, width = image.shape[:2]
        faces: list[DetectedFace] = []
        for index in range(bboxes.shape[0]):
            face = Face(
                bbox=bboxes[index, 0:4],
                kps=kpss[index] if kpss is not None else None,
                det_score=bboxes[index, 4],
            )
            recognizer.get(image, face)
            x1, y1, x2, y2 = (int(round(v)) for v in face.bbox)
            bbox = (max(0, x1), max(0, y1), min(width, x2), min(height, y2))
            embedding = np.asarray(face.normed_embedding, dtype=np.float32)
            faces.append(
                DetectedFace(bbox=bbox, embedding=embedding, det_score=float(face.det_score))
            )
        return faces
