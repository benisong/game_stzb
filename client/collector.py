from __future__ import annotations

import random
import time
from typing import Callable

from client.interfaces import (
    CaptureSource,
    ConfidenceScorer,
    DictionaryRepository,
    Navigator,
    ReviewQueue,
    TemplateParser,
)
from client.models import Frame, RawRecord, Record
from client.templates import BoardTemplate

_LIST_FIELDS = {
    "generals": ("general_1", "general_2", "general_3"),
    "troop_types": ("troop_1", "troop_2", "troop_3"),
    "skills": ("skill_1", "skill_2"),
}

_TEXT_FIELDS = (
    "attacker", "defender", "alliance", "coord",
    "occurred_at", "result", "casualties",
)


class Collector:
    def __init__(
        self,
        capture: CaptureSource,
        navigator: Navigator,
        cards: Callable,
        parser: TemplateParser,
        dictionary: DictionaryRepository,
        scorer: ConfidenceScorer,
        queue: ReviewQueue,
        template: BoardTemplate,
        threshold: float,
        max_cards: int,
        sleeper: Callable[[int], None] = time.sleep,
        jitter: tuple[int, int] = (80, 260),
    ) -> None:
        self._capture = capture
        self._navigator = navigator
        self._cards = cards
        self._parser = parser
        self._dictionary = dictionary
        self._scorer = scorer
        self._queue = queue
        self._template = template
        self._threshold = threshold
        self._max_cards = max_cards
        self._sleep = sleeper
        self._jitter = jitter

    def sync_dictionary(self, version: int | None) -> None:
        self._dictionary.sync(version)

    @staticmethod
    def _text(raw: RawRecord, field: str) -> str:
        result = raw.fields.get(field)
        return result.text if result else ""

    def _assemble(self, raw: RawRecord) -> Record:
        text = {field: self._text(raw, field) for field in _TEXT_FIELDS}
        lists = {
            "generals": [
                self._dictionary.correct_general(self._text(raw, source))
                for source in _LIST_FIELDS["generals"]
            ],
            "troop_types": [
                (raw.icons[source].label if raw.icons.get(source) else "")
                for source in _LIST_FIELDS["troop_types"]
            ],
            "skills": [
                self._dictionary.correct_skill(self._text(raw, source))
                for source in _LIST_FIELDS["skills"]
            ],
        }
        return Record(board=raw.board, **text, **lists)

    def collect(self, board: str) -> list[Record]:
        self._navigator.set_template(self._template)
        self._navigator.open_board(board)
        self._sleep(random.randint(*self._jitter))
        collected: list[Record] = []
        for _ in range(self._max_cards):
            frame = self._capture.screenshot()
            for x, y, width, height in self._cards(frame.image):
                card = frame.image[y:y + height, x:x + width]
                card_frame = Frame(image=card, width=width, height=height)
                raw = self._parser.parse(card_frame, self._template)
                record = self._assemble(raw)
                record.confidence = self._scorer.score(record)
                record.low_confidence = record.confidence < self._threshold
                if record.low_confidence:
                    self._queue.enqueue(record)
                collected.append(record)
            self._navigator.advance()
            if self._navigator.at_end():
                break
            self._sleep(random.randint(*self._jitter))
        return collected
