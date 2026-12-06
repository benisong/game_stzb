from __future__ import annotations

import cv2
import numpy as np


def detect_cards(
    image: np.ndarray,
    min_area_ratio: float = 0.04,
    min_width_ratio: float = 0.6,
) -> list[tuple[int, int, int, int]]:
    h, w = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 40, 120)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 5))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    boxes: list[tuple[int, int, int, int]] = []
    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        if cw < w * min_width_ratio:
            continue
        if (cw * ch) < (w * h) * min_area_ratio:
            continue
        boxes.append((x, y, cw, ch))
    boxes.sort(key=lambda b: b[1])
    return boxes