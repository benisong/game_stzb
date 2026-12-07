import pytest
import requests

from client.dictionary import HttpDictionary, fuzzy_correct
from client.errors import DictionaryError
from client.models import Knowledge, KnowledgeEntry


def test_fuzzy_correct_returns_exact_candidate():
    assert fuzzy_correct("张三", ["张三", "李四"]) == "张三"


def test_fuzzy_correct_returns_nearest_for_one_char_typo():
    assert fuzzy_correct("张二", ["张三", "李四"]) == "张三"


def test_fuzzy_correct_keeps_original_when_far():
    assert fuzzy_correct("完全无关", ["张三"]) == "完全无关"


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return FakeResponse(self.payload)


def test_http_dictionary_sync_parses_knowledge():
    payload = {
        "version": 3,
        "generals": [{"name": "张三", "alias": "", "troop_type": "骑", "icon_hash": "h"}],
        "skills": [{"name": "战法1", "alias": "", "troop_type": ""}],
    }
    session = FakeSession(payload)
    repo = HttpDictionary("https://x/api/knowledge", session=session)
    knowledge = repo.sync(None)
    assert knowledge.version == 3
    assert knowledge.generals[0].name == "张三"
    assert repo.correct("张二") == "张三"


def test_extra_server_fields_are_ignored():
    payload = {
        "version": 1,
        "generals": [{"name": "张三", "id": 9, "created_at": "x"}],
        "skills": [],
    }
    repo = HttpDictionary("https://x", session=FakeSession(payload))
    repo.sync(None)
    assert repo.correct_general("张三") == "张三"


def test_alias_maps_back_to_canonical_name():
    payload = {
        "version": 1,
        "generals": [{"name": "张三", "alias": "三哥", "troop_type": "骑"}],
        "skills": [],
    }
    repo = HttpDictionary("https://x", session=FakeSession(payload))
    repo.sync(None)
    assert repo.correct_general("三哥") == "张三"
    assert repo.correct("三哥") == "张三"


def test_version_param_forwarded_even_when_zero():
    session = FakeSession({"version": 0, "generals": [], "skills": []})
    repo = HttpDictionary("https://x", session=session)
    repo.sync(0)
    assert session.calls[0][1] == {"version": 0}


def test_skill_correction_uses_skill_names():
    payload = {
        "version": 1,
        "generals": [],
        "skills": [{"name": "战法1", "alias": ""}],
    }
    repo = HttpDictionary("https://x", session=FakeSession(payload))
    repo.sync(None)
    assert repo.correct_skill("战法1") == "战法1"


class BoomSession:
    def get(self, url, params=None, timeout=None):
        raise requests.RequestException("down")


class BadJsonResponse:
    def raise_for_status(self):
        return None

    def json(self):
        raise ValueError("bad json")


class BadJsonSession:
    def get(self, url, params=None, timeout=None):
        return BadJsonResponse()


def test_http_error_wrapped_as_dictionary_error():
    repo = HttpDictionary("https://x", session=BoomSession())
    with pytest.raises(DictionaryError):
        repo.sync(None)


def test_bad_json_wrapped_as_dictionary_error():
    repo = HttpDictionary("https://x", session=BadJsonSession())
    with pytest.raises(DictionaryError):
        repo.sync(None)


def test_entry_without_name_raises_dictionary_error():
    payload = {"version": 1, "generals": [{"alias": "x"}], "skills": []}
    repo = HttpDictionary("https://x", session=FakeSession(payload))
    with pytest.raises(DictionaryError):
        repo.sync(None)