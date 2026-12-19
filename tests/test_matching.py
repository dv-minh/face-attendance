import numpy as np
import pytest

from core.recognition.matching import (
    cosine_similarity,
    greedy_match,
    group_unknown_faces,
    student_score_matrix,
)

DIM = 512
THRESHOLD = 0.45


def unit(vector: np.ndarray) -> np.ndarray:
    return (vector / np.linalg.norm(vector)).astype(np.float32)


@pytest.fixture
def rng() -> np.random.Generator:
    return np.random.default_rng(42)


def random_vector(rng: np.random.Generator) -> np.ndarray:
    return unit(rng.standard_normal(DIM))


def near(base: np.ndarray, rng: np.random.Generator, noise: float = 0.3) -> np.ndarray:
    """Vector cùng người: gốc cộng nhiễu nhỏ (cosine với gốc khoảng 0.95)."""
    return unit(base + noise * rng.standard_normal(DIM) / np.sqrt(DIM))


def mix(a: np.ndarray, b: np.ndarray, weight_a: float) -> np.ndarray:
    return unit(weight_a * a + (1 - weight_a) * b)


def test_cosine_similarity_shape_and_values(rng: np.random.Generator) -> None:
    a = np.stack([random_vector(rng) for _ in range(3)])
    b = np.stack([a[0], random_vector(rng)])
    result = cosine_similarity(a, b)
    assert result.shape == (3, 2)
    assert result[0, 0] == pytest.approx(1.0, abs=1e-5)
    assert abs(result[1, 1]) < 0.2


def test_cosine_similarity_handles_unnormalized_and_empty(rng: np.random.Generator) -> None:
    v = random_vector(rng)
    assert cosine_similarity(v[None] * 7, v[None])[0, 0] == pytest.approx(1.0, abs=1e-5)
    assert cosine_similarity(np.zeros((0, DIM)), v[None]).shape == (0, 1)


def test_student_score_is_best_template_and_skips_students_without_templates(
    rng: np.random.Generator,
) -> None:
    person = random_vector(rng)
    face = near(person, rng)
    templates = {
        10: np.stack([random_vector(rng), near(person, rng), random_vector(rng)]),
        20: np.stack([random_vector(rng)]),
        30: np.zeros((0, DIM), dtype=np.float32),
    }
    scores, student_ids = student_score_matrix(face[None], templates)
    assert student_ids == [10, 20]
    expected = cosine_similarity(face[None], templates[10]).max()
    assert scores[0, 0] == pytest.approx(expected)
    assert scores[0, 0] > THRESHOLD > scores[0, 1]


def test_greedy_match_is_one_to_one_and_highest_pair_wins() -> None:
    # Hai mặt cùng giống sinh viên 0; mặt 1 giống hơn nên được nhận, mặt 0 lấy sinh viên 1.
    scores = np.array([[0.70, 0.60], [0.90, 0.20]], dtype=np.float32)
    assert greedy_match(scores, THRESHOLD) == {
        1: (0, pytest.approx(0.90)),
        0: (1, pytest.approx(0.60)),
    }


def test_greedy_match_leaves_loser_unknown_when_no_other_student_passes() -> None:
    scores = np.array([[0.70], [0.90]], dtype=np.float32)
    matches = greedy_match(scores, THRESHOLD)
    assert set(matches) == {1}


def test_greedy_match_ignores_scores_below_threshold() -> None:
    scores = np.array([[0.44, 0.10]], dtype=np.float32)
    assert greedy_match(scores, THRESHOLD) == {}


def test_greedy_match_empty_inputs() -> None:
    assert greedy_match(np.zeros((0, 3), dtype=np.float32), THRESHOLD) == {}
    assert greedy_match(np.zeros((2, 0), dtype=np.float32), THRESHOLD) == {}


def test_end_to_end_recognises_correct_students(rng: np.random.Generator) -> None:
    people = [random_vector(rng) for _ in range(5)]
    templates = {100 + i: np.stack([near(p, rng)]) for i, p in enumerate(people)}
    stranger = random_vector(rng)
    faces = np.stack([near(people[3], rng), stranger, near(people[0], rng)])

    scores, student_ids = student_score_matrix(faces, templates)
    matches = greedy_match(scores, THRESHOLD)

    recognised = {face: student_ids[column] for face, (column, _) in matches.items()}
    assert recognised == {0: 103, 2: 100}


def test_group_same_person_across_photos(rng: np.random.Generator) -> None:
    a, b = random_vector(rng), random_vector(rng)
    embeddings = np.stack([near(a, rng), near(b, rng), near(a, rng), near(b, rng)])
    labels = group_unknown_faces(embeddings, [1, 1, 2, 2], threshold=0.5)
    assert labels[0] == labels[2]
    assert labels[1] == labels[3]
    assert labels[0] != labels[1]
    assert sorted(set(labels)) == [0, 1]


def test_group_never_merges_faces_from_same_photo(rng: np.random.Generator) -> None:
    a = random_vector(rng)
    embeddings = np.stack([near(a, rng), near(a, rng)])
    assert group_unknown_faces(embeddings, [7, 7], threshold=0.5) == [0, 1]


def test_group_does_not_chain_two_people_through_a_bridge(rng: np.random.Generator) -> None:
    # Ảnh 1 có hai người A và B; mặt X ở ảnh 2 giống cả hai. X chỉ được gộp với người giống
    # hơn (A); B không được kéo vào cùng nhóm qua X.
    a, b = random_vector(rng), random_vector(rng)
    bridge = mix(a, b, 0.6)
    embeddings = np.stack([a, b, bridge])
    labels = group_unknown_faces(embeddings, [1, 1, 2], threshold=0.5)
    assert labels[2] == labels[0]
    assert labels[1] != labels[0]


def test_group_empty_and_below_threshold(rng: np.random.Generator) -> None:
    assert group_unknown_faces(np.zeros((0, DIM), dtype=np.float32), [], 0.5) == []
    embeddings = np.stack([random_vector(rng), random_vector(rng)])
    assert group_unknown_faces(embeddings, [1, 2], threshold=0.5) == [0, 1]
