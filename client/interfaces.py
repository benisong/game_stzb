from __future__ import annotations

from typing import Callable, Protocol

import numpy as np

from client.models import (
    Frame,
    Knowledge,
    MatchResult,
    RawRecord,
    Record,
    TextResult,
)


class CaptureSource(Protocol):
    def screenshot(self) -> Frame: ...
    def tap(self, x: int, y: int) -> None: ...
    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int) -> None: ...


class Navigator(Protocol):
    def open_board(self, board: str) -> None: ...
    def advance(self) -> None: ...
    def at_end(self) -> bool: ...


class TemplateParser(Protocol):
    def parse(self, frame: Frame, template: "Template") -> RawRecord: ...


class OcrEngine(Protocol):
    def recognize(self, image: np.ndarray) -> TextResult: ...


class IconMatcher(Protocol):
    def match(
        self, image: np.ndarray, candidates: list[tuple[str, np.ndarray]]
    ) -> MatchResult: ...


class DictionaryRepository(Protocol):
    def sync(self, version: int | None) -> Knowledge: ...
    def correct(self, text: str) -> str: ...


class ConfidenceScorer(Protocol):
    def score(self, record: Record) -> float: ...


class LocalStore(Protocol):
    def save_batch(self, records: list[Record]) -> str: ...
    def pending_batches(self) -> list[str]: ...
    def load_batch(self, batch_id: str) -> list[Record]: ...
    def mark_uploaded(self, batch_id: str) -> None: ...


class Signer(Protocol):
    def sign(self, body: bytes) -> str: ...


class Uploader(Protocol):
    def upload(self, batch_id: str, records: list[Record], signer: Signer) -> None: ...


class ReviewQueue(Protocol):
    def enqueue(self, record: Record) -> None: ...
    def pending(self) -> list[Record]: ...
    def replace(self, index: int, record: Record) -> None: ...
    def remove(self, index: int) -> None: ...


Reviewer = Callable[[list[Record]], list[Record]]


class Template(Protocol):
    board: str
    fields: dict[str, tuple[float, float, float, float]]
    icon_regions: dict[str, tuple[float, float, float, float]]
    end_marker: "EndMarker"
    scroll: "ScrollSpec"


class EndMarker(Protocol):
    region: tuple[float, float, float, float]
    template: str
    threshold: float


class ScrollSpec(Protocol):
    x: float
    y1: float
    y2: float
    duration_ms: int
