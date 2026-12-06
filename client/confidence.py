from __future__ import annotations

from client.models import Record


class FieldConfidenceScorer:
    _KEYS = (
        "attacker", "defender", "alliance", "coord",
        "generals", "troop_types", "skills",
        "occurred_at", "result", "casualties",
    )

    def score(self, record: Record) -> float:
        filled = 0
        for key in self._KEYS:
            value = getattr(record, key)
            if isinstance(value, list):
                if value and all(v for v in value):
                    filled += 1
            elif value:
                filled += 1
        return filled / len(self._KEYS)
