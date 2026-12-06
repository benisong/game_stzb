from __future__ import annotations

from typing import Any

import numpy as np

from client.models import TextResult


class PaddleOcrEngine:
    def __init__(self, backend: Any | None = None) -> None:
        if backend is None:
            from paddleocr import PaddleOCR

            backend = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
        self._backend = backend

    def recognize(self, image: np.ndarray) -> TextResult:
        result = self._backend.ocr(image, cls=True) or []
        texts: list[str] = []
        confidences: list[float] = []
        for line in result:
            for item in line:
                text, conf = item[1]
                texts.append(text)
                confidences.append(float(conf))
        if not texts:
            return TextResult(text="", confidence=0.0)
        return TextResult(
            text="".join(texts),
            confidence=sum(confidences) / len(confidences),
        )