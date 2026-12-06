from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

import requests

from client.models import Knowledge, KnowledgeEntry


def fuzzy_correct(text: str, candidates: list[str], threshold: float = 0.5) -> str:
    if not text or not candidates:
        return text
    if text in candidates:
        return text
    best = max(candidates, key=lambda c: SequenceMatcher(None, text, c).ratio())
    score = SequenceMatcher(None, text, best).ratio()
    return best if score >= threshold else text


class HttpDictionary:
    def __init__(self, url: str, session: Any | None = None) -> None:
        self._url = url
        self._session = session or requests.Session()
        self._generals: list[str] = []
        self._skills: list[str] = []
        self._version = 0

    def sync(self, version: int | None) -> Knowledge:
        params = {"version": version} if version else {}
        resp = self._session.get(self._url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        knowledge = Knowledge(
            version=int(data.get("version", 0)),
            generals=[KnowledgeEntry(**g) for g in data.get("generals", [])],
            skills=[KnowledgeEntry(**s) for s in data.get("skills", [])],
        )
        self._generals = [g.name for g in knowledge.generals] + [
            g.alias for g in knowledge.generals if g.alias
        ]
        self._skills = [s.name for s in knowledge.skills] + [
            s.alias for s in knowledge.skills if s.alias
        ]
        self._version = knowledge.version
        return knowledge

    def correct(self, text: str) -> str:
        return fuzzy_correct(text, self._generals + self._skills)