"""Engine SQLite, session và chuyển đổi embedding ↔ BLOB."""

import sqlite3

import numpy as np
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import sessionmaker

from core import config
from core.db.models import Base


def _set_sqlite_pragmas(dbapi_connection: sqlite3.Connection, _record: object) -> None:
    # busy_timeout và foreign_keys chỉ có hiệu lực theo từng kết nối nên đặt ở event connect.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute(f"PRAGMA busy_timeout={config.SQLITE_BUSY_TIMEOUT_MS}")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(url: str) -> Engine:
    db_engine = create_engine(url)
    event.listen(db_engine, "connect", _set_sqlite_pragmas)
    return db_engine


config.DATA_DIR.mkdir(parents=True, exist_ok=True)
engine: Engine = create_db_engine(f"sqlite:///{config.DB_PATH.as_posix()}")
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def init_db(db_engine: Engine = engine) -> None:
    Base.metadata.create_all(db_engine)


def embedding_to_blob(vector: np.ndarray) -> bytes:
    """Luôn ép float32 trước khi ghi: numpy có thể đã đẩy lên float64 (4096 byte)."""
    vector32 = np.asarray(vector, dtype=np.float32).reshape(-1)
    if vector32.shape[0] != config.EMBEDDING_DIM:
        raise ValueError(f"Embedding phải có {config.EMBEDDING_DIM} chiều")
    return vector32.tobytes()


def blob_to_embedding(blob: bytes) -> np.ndarray:
    vector = np.frombuffer(blob, dtype=np.float32)
    if vector.shape[0] != config.EMBEDDING_DIM:
        raise ValueError(f"Embedding phải có {config.EMBEDDING_DIM} chiều")
    return vector
