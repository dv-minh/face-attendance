"""CSDL SQLite tạm, thư mục ảnh tạm và engine nhận diện giả (không nạp model thật)."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pytest
from sqlalchemy.orm import Session, sessionmaker

from core import config
from core.db.models import FaceTemplate
from core.db.session import create_db_engine, embedding_to_blob, init_db
from core.recognition.imaging import BBox

DIM = config.EMBEDDING_DIM


@dataclass(frozen=True)
class FakeFace:
    bbox: BBox
    embedding: np.ndarray
    det_score: float = 0.9


class FakeEngine:
    """Trả lần lượt danh sách mặt đã đặt trước cho mỗi ảnh được đưa vào."""

    def __init__(self, det_size: int = 1280) -> None:
        self.det_size = det_size
        self.queue: list[list[FakeFace]] = []

    def push(self, *embeddings: np.ndarray) -> None:
        faces = [
            FakeFace(bbox=(10 + 30 * i, 10, 35 + 30 * i, 40), embedding=vector)
            for i, vector in enumerate(embeddings)
        ]
        self.queue.append(faces)

    def detect(self, image: np.ndarray, det_size: int | None = None) -> list[FakeFace]:
        return self.queue.pop(0)


def unit(vector: np.ndarray) -> np.ndarray:
    return (vector / np.linalg.norm(vector)).astype(np.float32)


def near(base: np.ndarray, rng: np.random.Generator, noise: float = 0.3) -> np.ndarray:
    """Vector cùng người với `base` (cosine khoảng 0.95)."""
    return unit(base + noise * rng.standard_normal(DIM) / np.sqrt(DIM))


def add_template(db: Session, student_id: int, vector: np.ndarray, slot: int = 1) -> None:
    db.add(
        FaceTemplate(
            student_id=student_id,
            slot=slot,
            embedding=embedding_to_blob(vector),
            image_key="templates/fake.jpg",
            source="class_photo",
        )
    )
    db.commit()


@pytest.fixture
def rng() -> np.random.Generator:
    return np.random.default_rng(7)


@pytest.fixture
def random_vector(rng: np.random.Generator) -> Callable[[], np.ndarray]:
    return lambda: unit(rng.standard_normal(DIM))


@pytest.fixture
def images_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "images"
    monkeypatch.setattr(config, "IMAGES_DIR", folder)
    return folder


@pytest.fixture
def db(tmp_path: Path, images_dir: Path) -> Iterator[Session]:
    db_engine = create_db_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    init_db(db_engine)
    with sessionmaker(db_engine, expire_on_commit=False)() as session:
        yield session
    db_engine.dispose()


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


@pytest.fixture
def photo_bytes() -> bytes:
    image = np.full((120, 160, 3), 128, dtype=np.uint8)
    ok, buffer = cv2.imencode(".jpg", image)
    assert ok
    return buffer.tobytes()
