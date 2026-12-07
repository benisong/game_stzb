from __future__ import annotations

import cv2
import numpy as np

from client.models import MatchResult


class OpenCvIconMatcher:
    def __init__(
        self, method: int = cv2.TM_CCOEFF_NORMED, min_confidence: float = 0.5
    ) -> None:
        self._method = method
        self._min_confidence = min_confidence

    @staticmethod
    def _gray(image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return image
        if image.shape[2] == 4:
            return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def match(
        self, image: np.ndarray, candidates: list[tuple[str, np.ndarray]]
    ) -> MatchResult:
        if image is None or image.size == 0:
            return MatchResult(label="", confidence=0.0)
        target = self._gray(image)
        ih, iw = target.shape[:2]
        best_label = ""
        best_score = 0.0
        for label, templ in candidates:
            if templ is None or templ.size == 0:
                continue
            tpl = self._gray(templ)
            th, tw = tpl.shape[:2]
            if th > ih or tw > iw:
                scale = min(ih / th, iw / tw)
                tpl = cv2.resize(
                    tpl, (max(1, int(tw * scale)), max(1, int(th * scale)))
                )
            result = cv2.matchTemplate(target, tpl, self._method)
            score = float(result.max())
            if score != score:
                continue
            if score > best_score:
                best_label = label
                best_score = score
        if best_score < self._min_confidence:
            return MatchResult(label="", confidence=0.0)
        return MatchResult(label=best_label, confidence=best_score)