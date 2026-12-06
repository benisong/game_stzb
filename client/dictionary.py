from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

import requests

from client.errors import DictionaryError
from client.models import Knowledge, KnowledgeEntry


def fuzzy_correct(text: str, candidates: list[str], threshold: float = 0.5) -> str:
    if not text or not candidates:
        return text
    if text in candidates:
        return text
    best = ""
    best_score = 0.0
    for candidate in candidates:
        score = SequenceMatcher(None, text, candidate).ratio()
        if score > best_score:
            best = candidate
            best_score = score
    return best if best_score >= threshold else text


def _parse_entry(raw: Any) -> KnowledgeEntry:
    if not isinstance(raw, dict) or not raw.get("name"):
        raise DictionaryError("词条缺少 name")
    return KnowledgeEntry(
        name=str(raw["name"]),
        alias=str(raw.get("alias") or ""),
        troop_type=str(raw.get("troop_type") or ""),
        icon_hash=str(raw.get("icon_hash") or ""),
    )


def _canonical_maps(
    entries: list[KnowledgeEntry],
) -> tuple[list[str], dict[str, str]]:
    canonicals: list[str] = []
    aliases: dict[str, str] = {}
    for entry in entries:
        if entry.name not in canonicals:
            canonicals.append(entry.name)
        aliases[entry.name] = entry.name
        alias = entry.alias.strip()
        if alias and alias not in canonicals:
            aliases.setdefault(alias, entry.name)
    return canonicals, aliases


class HttpDictionary:
    def __init__(self, url: str, session: Any | None = None) -> None:
        self._url = url
        self._session = session or requests.Session()
        self._general_names: list[str] = []
        self._general_alias: dict[str, str] = {}
        self._skill_names: list[str] = []
        self._skill_alias: dict[str, str] = {}
        self._all_names: list[str] = []
        self._all_alias: dict[str, str] = {}
        self._version = 0

    def sync(self, version: int | None) -> Knowledge:
        params = {"version": version} if version is not None else {}
        try:
            resp = self._session.get(self._url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            raise DictionaryError(f"词典同步失败: {exc}") from exc
        if not isinstance(data, dict):
            raise DictionaryError("词典响应必须是对象")
        try:
            knowledge = Knowledge(
                version=int(data.get("version") or 0),
                generals=[_parse_entry(g) for g in (data.get("generals") or [])],
                skills=[_parse_entry(s) for s in (data.get("skills") or [])],
            )
        except DictionaryError:
            raise
        except (TypeError, ValueError) as exc:
            raise DictionaryError(f"词典解析失败: {exc}") from exc
        self._general_names, self._general_alias = _canonical_maps(knowledge.generals)
        self._skill_names, self._skill_alias = _canonical_maps(knowledge.skills)
        self._all_names = self._general_names + [
            n for n in self._skill_names if n not in self._general_names
        ]
        self._all_alias = {**self._skill_alias, **self._general_alias}
        self._version = knowledge.version
        return knowledge

    @staticmethod
    def _resolve(
        text: str, canonicals: list[str], aliases: dict[str, str]
    ) -> str:
        if not text:
            return text
        if text in aliases:
            return aliases[text]
        return fuzzy_correct(text, canonicals)

    def correct_general(self, text: str) -> str:
        return self._resolve(text, self._general_names, self._general_alias)

    def correct_skill(self, text: str) -> str:
        return self._resolve(text, self._skill_names, self._skill_alias)

    def correct(self, text: str) -> str:
        return self._resolve(text, self._all_names, self._all_alias)