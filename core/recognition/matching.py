"""So khớp mặt với ảnh mẫu: hàm thuần, nhận numpy, trả kết quả, không đụng CSDL hay file."""

import numpy as np


def _normalize(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.maximum(norms, 1e-12)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Ma trận cosine (n, m) giữa n vector của `a` và m vector của `b`."""
    a = np.asarray(a, dtype=np.float32).reshape(-1, a.shape[-1])
    b = np.asarray(b, dtype=np.float32).reshape(-1, b.shape[-1])
    if a.shape[0] == 0 or b.shape[0] == 0:
        return np.zeros((a.shape[0], b.shape[0]), dtype=np.float32)
    return _normalize(a) @ _normalize(b).T


def student_score_matrix(
    face_embeddings: np.ndarray, templates: dict[int, np.ndarray]
) -> tuple[np.ndarray, list[int]]:
    """Điểm của mỗi (mặt, sinh viên) = điểm cao nhất trong các ô ảnh mẫu của sinh viên đó.

    Sinh viên chưa có ô nào bị bỏ qua (luôn tính vắng). Trả về ma trận (số mặt, số sinh viên)
    và danh sách student_id theo thứ tự cột.
    """
    student_ids = [sid for sid, vectors in templates.items() if len(vectors) > 0]
    scores = np.zeros((len(face_embeddings), len(student_ids)), dtype=np.float32)
    if len(face_embeddings) == 0:
        return scores, student_ids
    for column, student_id in enumerate(student_ids):
        scores[:, column] = cosine_similarity(face_embeddings, templates[student_id]).max(axis=1)
    return scores, student_ids


def greedy_match(scores: np.ndarray, threshold: float) -> dict[int, tuple[int, float]]:
    """Ghép cặp 1–1 tham lam: duyệt các cặp đạt ngưỡng theo điểm giảm dần.

    Trả về {chỉ số mặt: (chỉ số cột sinh viên, điểm)}; mặt không có trong kết quả là chưa xác định.
    """
    face_indices, student_indices = np.nonzero(scores >= threshold)
    pair_scores = scores[face_indices, student_indices]
    order = np.argsort(-pair_scores, kind="stable")

    matches: dict[int, tuple[int, float]] = {}
    taken_students: set[int] = set()
    for k in order:
        face, student = int(face_indices[k]), int(student_indices[k])
        if face in matches or student in taken_students:
            continue
        matches[face] = (student, float(pair_scores[k]))
        taken_students.add(student)
    return matches


def group_unknown_faces(
    embeddings: np.ndarray, photo_ids: list[int], threshold: float
) -> list[int]:
    """Gộp các mặt chưa xác định là cùng một người giữa các ảnh của buổi.

    Duyệt các cặp mặt khác ảnh đạt ngưỡng theo độ giống giảm dần; hai nhóm chỉ được gộp
    khi không có chung ảnh nào (một người không xuất hiện hai lần trong cùng một ảnh),
    nhờ vậy chuỗi bắc cầu không gộp nhầm hai người. Trả về nhãn nhóm 0..k-1 theo thứ tự mặt.
    """
    count = len(photo_ids)
    if len(embeddings) != count:
        raise ValueError("Số vector và số photo_id phải bằng nhau")
    parent = list(range(count))
    photos_of: list[set[int]] = [{photo_id} for photo_id in photo_ids]

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    similarity = cosine_similarity(embeddings, embeddings) if count else np.zeros((0, 0))
    rows, cols = np.triu_indices(count, k=1)
    candidates = [
        (float(similarity[i, j]), int(i), int(j))
        for i, j in zip(rows, cols, strict=True)
        if photo_ids[i] != photo_ids[j] and similarity[i, j] >= threshold
    ]
    candidates.sort(key=lambda item: -item[0])

    for _, i, j in candidates:
        root_i, root_j = find(i), find(j)
        if root_i == root_j or photos_of[root_i] & photos_of[root_j]:
            continue
        parent[root_j] = root_i
        photos_of[root_i] |= photos_of[root_j]

    labels: dict[int, int] = {}
    return [labels.setdefault(find(i), len(labels)) for i in range(count)]
