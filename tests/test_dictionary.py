from client.dictionary import HttpDictionary, fuzzy_correct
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
        self.urls = []

    def get(self, url, params=None, timeout=None):
        self.urls.append(url)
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