import numpy as np
from client.icons import OpenCvIconMatcher


def _patch(color: int) -> np.ndarray:
    img = np.zeros((40, 40, 3), dtype=np.uint8)
    img[10:30, 10:30] = color
    return img


def test_matches_identical_template():
    target = _patch(200)
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("骑", target.copy()), ("弓", _patch(50))])
    assert res.label == "骑"
    assert res.confidence > 0.9


def test_no_candidates_returns_empty():
    matcher = OpenCvIconMatcher()
    res = matcher.match(_patch(10), [])
    assert res.label == ""
    assert res.confidence == 0.0


def test_picks_structurally_closest_independent_of_order():
    target = _patch(200)
    other = np.zeros((40, 40, 3), dtype=np.uint8)
    other[2:8, 2:8] = 200
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("弓", other), ("骑", target.copy())])
    assert res.label == "骑"


def test_grayscale_candidate_is_accepted():
    target = _patch(200)
    gray = np.zeros((40, 40), dtype=np.uint8)
    gray[10:30, 10:30] = 200
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("骑", gray)])
    assert res.label == "骑"


def test_oversized_template_is_resized():
    target = _patch(200)
    big = np.zeros((200, 200, 3), dtype=np.uint8)
    big[50:150, 50:150] = 200
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("骑", big)])
    assert res.label == "骑"


def test_below_min_confidence_returns_empty():
    target = _patch(200)
    matcher = OpenCvIconMatcher(min_confidence=1.01)
    res = matcher.match(target, [("骑", target.copy())])
    assert res.label == ""
    assert res.confidence == 0.0


def test_empty_image_returns_empty():
    matcher = OpenCvIconMatcher()
    res = matcher.match(np.zeros((0, 0, 3), dtype=np.uint8), [("骑", _patch(200))])
    assert res.label == ""
    assert res.confidence == 0.0