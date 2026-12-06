import numpy as np

from client.cards import detect_cards


def test_detects_two_light_cards_on_dark_background():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[50:250, 100:1180] = 245
    img[300:500, 100:1180] = 245
    boxes = detect_cards(img)
    assert len(boxes) == 2
    x, y, w, h = boxes[0]
    assert 90 <= x <= 110
    assert 40 <= y <= 60
    assert w > 1000


def test_blank_returns_empty():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    assert detect_cards(img) == []