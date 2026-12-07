from __future__ import annotations

import numpy as np

from client.models import Frame, Knowledge, MatchResult, RawRecord, Record, TextResult


def make_frame(width: int = 1280, height: int = 720) -> Frame:
    img = np.full((height, width, 3), 255, dtype=np.uint8)
    return Frame(image=img, width=width, height=height)


class FakeCapture:
    def __init__(self, frames: list[Frame] | None = None) -> None:
        self.frames = frames or [make_frame()]
        self.index = 0
        self.taps: list[tuple[int, int]] = []
        self.swipes: list[tuple[int, int, int, int, int]] = []

    def screenshot(self) -> Frame:
        frame = self.frames[min(self.index, len(self.frames) - 1)]
        self.index += 1
        return frame

    def tap(self, x: int, y: int) -> None:
        self.taps.append((x, y))

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int) -> None:
        self.swipes.append((x1, y1, x2, y2, duration_ms))


class FakeOcr:
    def __init__(self, texts: dict[str, tuple[str, float]]) -> None:
        self.texts = texts

    def recognize(self, image: np.ndarray) -> TextResult:
        key = str(image.shape)
        text, conf = self.texts.get(key, ("", 0.0))
        return TextResult(text=text, confidence=conf)


class FakeIconMatcher:
    def __init__(self, label: str = "骑", confidence: float = 0.99) -> None:
        self.label = label
        self.confidence = confidence

    def match(self, image: np.ndarray, candidates) -> MatchResult:
        return MatchResult(label=self.label, confidence=self.confidence)


class FakeDictionary:
    def __init__(self, knowledge: Knowledge | None = None) -> None:
        self.knowledge = knowledge or Knowledge(version=1)
        self.corrections: dict[str, str] = {}

    def sync(self, version: int | None) -> Knowledge:
        return self.knowledge

    def correct(self, text: str) -> str:
        return self.corrections.get(text, text)

    def correct_general(self, text: str) -> str:
        return self.corrections.get(text, text)

    def correct_skill(self, text: str) -> str:
        return self.corrections.get(text, text)


class FakeStore:
    def __init__(self) -> None:
        self.batches: dict[str, list[Record]] = {}
        self.uploaded: set[str] = set()

    def save_batch(self, records: list[Record]) -> str:
        batch_id = f"b{len(self.batches) + 1}"
        self.batches[batch_id] = records
        return batch_id

    def pending_batches(self) -> list[str]:
        return [b for b in self.batches if b not in self.uploaded]

    def load_batch(self, batch_id: str) -> list[Record]:
        return self.batches[batch_id]

    def mark_uploaded(self, batch_id: str) -> None:
        self.uploaded.add(batch_id)


class FakeSigner:
    def sign(self, body: bytes) -> str:
        return "sig"


class FakeUploader:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def upload(self, batch_id: str, records: list[Record]) -> None:
        self.sent.append(batch_id)


class FakeParser:
    def __init__(self, records: list[RawRecord]) -> None:
        self.records = records

    def parse(self, frame: Frame, template) -> RawRecord:
        return self.records.pop(0)
