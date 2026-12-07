import json
from pathlib import Path

import numpy as np

import pytest

from client.errors import TemplateError
from client.models import Frame, TextResult, MatchResult
from client.templates import BoardTemplate, load_template
from client.parsers.attack import AttackParser


class RecordingOcr:
    def __init__(self) -> None:
        self.calls = 0

    def recognize(self, image):
        self.calls += 1
        value = f"t{self.calls}"
        return TextResult(text=value, confidence=0.9)


class FixedIcon:
    def __init__(self) -> None:
        self.last_candidates = None

    def match(self, image, candidates):
        self.last_candidates = candidates
        return MatchResult(label="骑", confidence=0.95)


def _template(tmp_path: Path) -> BoardTemplate:
    data = {
        "board": "attack",
        "fields": {
            "attacker": [0.1, 0.1, 0.2, 0.05],
            "defender": [0.1, 0.2, 0.2, 0.05],
            "alliance": [0.1, 0.3, 0.2, 0.05],
            "coord": [0.1, 0.4, 0.2, 0.05],
            "general_1": [0.1, 0.5, 0.1, 0.1],
            "general_2": [0.2, 0.5, 0.1, 0.1],
            "general_3": [0.3, 0.5, 0.1, 0.1],
            "skill_1": [0.1, 0.6, 0.1, 0.05],
            "skill_2": [0.2, 0.6, 0.1, 0.05],
            "occurred_at": [0.5, 0.1, 0.2, 0.05],
            "result": [0.5, 0.2, 0.1, 0.05],
            "casualties": [0.5, 0.3, 0.1, 0.05],
        },
        "icon_regions": {
            "troop_1": [0.1, 0.7, 0.05, 0.05],
            "troop_2": [0.2, 0.7, 0.05, 0.05],
            "troop_3": [0.3, 0.7, 0.05, 0.05],
        },
        "end_marker": {"region": [0.4, 0.9, 0.2, 0.05], "template": "end.png", "threshold": 0.9},
        "scroll": {"x": 0.5, "y1": 0.8, "y2": 0.3, "duration_ms": 300},
    }
    p = tmp_path / "attack.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return load_template(p)


def test_parse_collects_fields_and_icons(tmp_path):
    template = _template(tmp_path)
    frame = Frame(image=np.zeros((720, 1280, 3), dtype=np.uint8), width=1280, height=720)
    parser = AttackParser(template, RecordingOcr(), FixedIcon())
    raw = parser.parse(frame, template)
    assert raw.board == "attack"
    assert raw.fields["attacker"].text == "t1"
    assert raw.icons["troop_1"].label == "骑"
    assert raw.card_image.shape[0] == 720


def test_parser_crops_field_regions(tmp_path):
    template = _template(tmp_path)
    frame = Frame(image=np.zeros((100, 100, 3), dtype=np.uint8), width=100, height=100)
    ocr = RecordingOcr()
    parser = AttackParser(template, ocr, FixedIcon())
    parser.parse(frame, template)
    assert ocr.calls == 12


def test_icons_none_yields_empty_labels(tmp_path):
    template = _template(tmp_path)
    frame = Frame(image=np.zeros((100, 100, 3), dtype=np.uint8), width=100, height=100)
    parser = AttackParser(template, RecordingOcr(), None)
    raw = parser.parse(frame, template)
    assert raw.icons["troop_1"].label == ""


def test_icon_candidates_forwarded(tmp_path):
    template = _template(tmp_path)
    frame = Frame(image=np.zeros((100, 100, 3), dtype=np.uint8), width=100, height=100)
    icon = FixedIcon()
    candidates = [("骑", np.zeros((5, 5, 3), dtype=np.uint8))]
    parser = AttackParser(template, RecordingOcr(), icon, icon_candidates=candidates)
    parser.parse(frame, template)
    assert icon.last_candidates is candidates


def test_load_template_missing_key_raises_template_error(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text('{"board": "attack"}', encoding="utf-8")
    with pytest.raises(TemplateError):
        load_template(p)


def test_load_template_bad_json_raises_template_error(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(TemplateError):
        load_template(p)


def test_load_template_invalid_region_raises(tmp_path):
    _template(tmp_path)
    data = json.loads((tmp_path / "attack.json").read_text("utf-8"))
    data["fields"]["attacker"] = [1.5, 0.1, 0.2, 0.05]
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(TemplateError):
        load_template(p)
