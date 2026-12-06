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
        """识别单个字段区域。

        约定：字段区域通常单行；若出现多行，直接拼接（不加分隔符）。
        后端返回结构异常的行/项会被跳过，不影响其余识别结果。
        """
        result = self._backend.ocr(image, cls=True) or []
        texts: list[str] = []
        confidences: list[float] = []
        for line in result:
            if not line:
                continue
            for item in line:
                if not item or len(item) < 2:
                    continue
                value = item[1]
                if not isinstance(value, (list, tuple)) or len(value) < 2:
                    continue
                text, conf = value
                texts.append(str(text))
                confidences.append(float(conf))
        if not texts:
            return TextResult(text="", confidence=0.0)
        return TextResult(
            text="".join(texts),
            confidence=sum(confidences) / len(confidences),
        )