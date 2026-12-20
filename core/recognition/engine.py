"""Bọc InsightFace: ảnh BGR → danh sách mặt (bbox, vector 512D đã chuẩn hóa)."""

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from insightface.app import FaceAnalysis
from insightface.utils.face_align import arcface_dst
from skimage.transform import SimilarityTransform

from core.recognition.imaging import BBox

ARCFACE_BASE_SIZE = 112  # arcface_dst của InsightFace là tọa độ 5 điểm mốc trong ảnh 112×112


@dataclass(frozen=True)
class DetectedFace:
    bbox: BBox
    embedding: np.ndarray
    det_score: float


def _align_face(image: np.ndarray, landmarks: np.ndarray, size: int) -> np.ndarray | None:
    """Căn mặt theo 5 điểm mốc về ảnh size×size đúng như ArcFace yêu cầu; None nếu không căn được.

    Giống `insightface.utils.face_align.norm_crop`, nhưng dùng `SimilarityTransform.from_estimate`:
    InsightFace 2.2 (bản mới nhất) vẫn gọi `.estimate()` đã bị scikit-image deprecate từ 0.26
    (sẽ bỏ ở scikit-image 2.2) và in cảnh báo FutureWarning cho từng mặt.
    """
    transform = SimilarityTransform.from_estimate(
        landmarks, arcface_dst * (size / ARCFACE_BASE_SIZE)
    )
    if not transform:
        return None
    return cv2.warpAffine(image, transform.params[0:2, :], (size, size), borderValue=0.0)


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
            aligned = _align_face(image, kpss[index], recognizer.input_size[0])
            if aligned is None:
                continue
            vector = recognizer.get_feat(aligned).flatten()
            x1, y1, x2, y2 = (int(round(v)) for v in bboxes[index, 0:4])
            faces.append(
                DetectedFace(
                    bbox=(max(0, x1), max(0, y1), min(width, x2), min(height, y2)),
                    embedding=(vector / np.linalg.norm(vector)).astype(np.float32),
                    det_score=float(bboxes[index, 4]),
                )
            )
        return faces
