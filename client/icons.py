from __future__ import annotations

import cv2
import numpy as np

from client.models import MatchResult


class OpenCvIconMatcher:
    def __init__(self, method: int = cv2.TM_CCOEFF_NORMED) -> None:
        self._method = method

    def match(
        self, image: np.ndarray, candidates: list[tuple[str, np.ndarray]]
    ) -> MatchResult:
        best_label = ""
        best_score = 0.0
        for label, templ in candidates:
            if templ is None or templ.size == 0:
                continue
            if templ.shape[0] > image.shape[0] or templ.shape[1] > image.shape[1]:
                templ = cv2.resize(templ, (image.shape[1], image.shape[0]))
            result = cv2.matchTemplate(image, templ, self._method)
            score = float(result.max())
            if score > best_score:
                best_label = label
                best_score = score
        return MatchResult(label=best_label, confidence=max(0.0, best_score))