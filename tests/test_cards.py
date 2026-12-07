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
    assert boxes[0][1] < boxes[1][1]
    assert boxes[1][3] >= 200


def test_same_row_boxes_sort_left_to_right():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[300:500, 800:1200] = 245
    img[300:500, 100:500] = 245
    boxes = detect_cards(img, min_width_ratio=0.25, min_area_ratio=0.01)
    assert len(boxes) == 2
    assert boxes[0][1] == boxes[1][1]
    assert boxes[0][0] < boxes[1][0]


def test_rejects_card_narrower_than_60_percent_width():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[100:300, 200:800] = 245
    assert detect_cards(img) == []


def test_rejects_contour_below_min_area():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[300:340, 100:868] = 245
    assert detect_cards(img) == []


def test_blank_returns_empty():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    assert detect_cards(img) == []
