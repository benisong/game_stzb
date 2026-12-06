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