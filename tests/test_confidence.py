from client.confidence import FieldConfidenceScorer
from client.models import Record


def _record(**kwargs) -> Record:
    base = dict(
        board="attack", attacker="张三", defender="李四", alliance="同盟",
        coord="(1,2)", generals=["甲", "乙", "丙"], troop_types=["骑", "步", "弓"],
        skills=["战法1", "战法2"], occurred_at="2026-12-05 10:00",
        result="胜", casualties="100",
    )
    base.update(kwargs)
    return Record(**base)


def test_empty_fields_lower_score():
    scorer = FieldConfidenceScorer()
    full = scorer.score(_record())
    empty = scorer.score(_record(defender="", coord=""))
    assert full > empty


def test_complete_record_is_one():
    assert FieldConfidenceScorer().score(_record()) == 1.0


def test_partial_list_lowers_score():
    partial = _record(generals=["甲", "", ""])
    assert FieldConfidenceScorer().score(partial) < 1.0
