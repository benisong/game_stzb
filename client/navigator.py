from __future__ import annotations

import time
from typing import Callable

from client.interfaces import CaptureSource, EndDetector
from client.templates import BoardTemplate


class TapNavigator:
    def __init__(
        self,
        capture: CaptureSource,
        entries: dict[str, list[tuple[int, int]]],
        end_detector: EndDetector,
        settle_seconds: float = 0.5,
        tap_settle_seconds: float = 0.4,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self._capture = capture
        self._entries = entries
        self._end_detector = end_detector
        self._settle_seconds = settle_seconds
        self._tap_settle_seconds = tap_settle_seconds
        self._sleep = sleeper
        self._template: BoardTemplate | None = None

    def set_template(self, template: BoardTemplate) -> None:
        self._template = template

    def open_board(self, board: str) -> None:
        for index, (x, y) in enumerate(self._entries.get(board, [])):
            if index:
                self._sleep(self._tap_settle_seconds)
            self._capture.tap(x, y)

    def advance(self) -> None:
        if self._template is None:
            raise RuntimeError("未设置模板")
        frame = self._capture.screenshot()
        spec = self._template.scroll
        self._capture.swipe(
            int(spec.x * frame.width),
            int(spec.y1 * frame.height),
            int(spec.x * frame.width),
            int(spec.y2 * frame.height),
            spec.duration_ms,
        )
        self._sleep(self._settle_seconds)

    def at_end(self) -> bool:
        if self._template is None:
            raise RuntimeError("未设置模板")
        frame = self._capture.screenshot()
        return self._end_detector.is_end(frame, self._template.end_marker)
