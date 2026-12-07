from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True, eq=False)
class Frame:
    image: np.ndarray
    width: int
    height: int


@dataclass
class TextResult:
    text: str
    confidence: float


@dataclass
class MatchResult:
    label: str
    confidence: float


@dataclass(eq=False)
class RawRecord:
    board: str
    fields: dict[str, TextResult]
    icons: dict[str, MatchResult]
    card_image: np.ndarray


@dataclass
class Record:
    board: str
    attacker: str
    defender: str
    alliance: str
    coord: str
    generals: list[str]
    troop_types: list[str]
    skills: list[str]
    occurred_at: str
    result: str
    casualties: str
    confidence: float = 0.0
    low_confidence: bool = False
    signature: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "board": self.board,
            "attacker": self.attacker,
            "defender": self.defender,
            "alliance": self.alliance,
            "coord": self.coord,
            "generals": self.generals,
            "troop_types": self.troop_types,
            "skills": self.skills,
            "occurred_at": self.occurred_at,
            "result": self.result,
            "casualties": self.casualties,
            "confidence": self.confidence,
            "low_confidence": self.low_confidence,
            "signature": self.signature,
        }


@dataclass
class KnowledgeEntry:
    name: str
    alias: str
    troop_type: str
    icon_hash: str = ""


@dataclass
class Knowledge:
    version: int
    generals: list[KnowledgeEntry] = field(default_factory=list)
    skills: list[KnowledgeEntry] = field(default_factory=list)
