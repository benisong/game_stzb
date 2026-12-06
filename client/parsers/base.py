from __future__ import annotations

import numpy as np

from client.interfaces import IconMatcher, OcrEngine
from client.models import Frame, MatchResult, RawRecord, TextResult
from client.templates import BoardTemplate, Region


class BaseParser:
    board = "base"

    def __init__(
        self,
        template: BoardTemplate,
        ocr: OcrEngine,
        icons: IconMatcher | None,
        icon_candidates: list[tuple[str, np.ndarray]] | None = None,
    ) -> None:
        self.template = template
        self.ocr = ocr
        self.icons = icons
        self.icon_candidates = icon_candidates or []

    @staticmethod
    def crop(image: np.ndarray, region: Region) -> np.ndarray:
        h, w = image.shape[:2]
        x, y, rw, rh = region
        x0 = max(0, int(x * w))
        y0 = max(0, int(y * h))
        x1 = min(w, x0 + max(1, int(rw * w)))
        y1 = min(h, y0 + max(1, int(rh * h)))
        return image[y0:y1, x0:x1]

    def parse(self, frame: Frame, template: BoardTemplate) -> RawRecord:
        fields: dict[str, TextResult] = {}
        for name, region in template.fields.items():
            fields[name] = self.ocr.recognize(self.crop(frame.image, region))
        icons: dict[str, MatchResult] = {}
        for name, region in template.icon_regions.items():
            if self.icons is None:
                icons[name] = MatchResult(label="", confidence=0.0)
            else:
                icons[name] = self.icons.match(
                    self.crop(frame.image, region), self.icon_candidates
                )
        return RawRecord(
            board=template.board,
            fields=fields,
            icons=icons,
            card_image=frame.image,
        )
