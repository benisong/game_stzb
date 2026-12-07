import numpy as np
from client.models import Frame, TextResult, MatchResult, Record


def test_frame_keeps_image_and_size():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    f = Frame(image=img, width=1280, height=720)
    assert f.width == 1280
    assert f.height == 720


def test_record_defaults():
    r = Record(
        board="attack",
        attacker="张三",
        defender="李四",
        alliance="同盟A",
        coord="(12,34)",
        generals=["甲", "乙", "丙"],
        troop_types=["骑", "骑", "弓"],
        skills=["战法1", "战法2"],
        occurred_at="2026-12-05 10:00",
        result="胜",
        casualties="100",
    )
    assert r.confidence == 0.0
    assert r.low_confidence is False
    assert r.signature == ""


def test_text_and_match_result():
    assert TextResult(text="x", confidence=0.9).text == "x"
    assert MatchResult(label="骑", confidence=0.8).label == "骑"


def test_frame_equality_does_not_crash_on_arrays():
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    a = Frame(image=img, width=10, height=10)
    b = Frame(image=img.copy(), width=10, height=10)
    assert (a == b) is False
    assert (a == a) is True
