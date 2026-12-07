from __future__ import annotations

from typing import Protocol

from client.interfaces import CaptureSource
from client.models import Frame
from client.templates import BoardTemplate, EndMarker


class EndDetector(Protocol):
    def is_end(self, frame: Frame, marker: EndMarker) -> bool: ...


class TapNavigator:
    def __init__(
        self,
        capture: CaptureSource,
        entries: dict[str, list[tuple[int, int]]],
        end_detector: EndDetector,
    ) -> None:
        self._capture = capture
        self._entries = entries
        self._end_detector = end_detector
        self._template: BoardTemplate | None = None

    def set_template(self, template: BoardTemplate) -> None:
        self._template = template

    def open_board(self, board: str) -> None:
        for x, y in self._entries.get(board, []):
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

    def at_end(self) -> bool:
        if self._template is None:
            raise RuntimeError("未设置模板")
        frame = self._capture.screenshot()
        return self._end_detector.is_end(frame, self._template.end_marker)
