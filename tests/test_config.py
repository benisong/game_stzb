from pathlib import Path

import pytest

from client.config import Config

_GOOD = """
adb_serial: "127.0.0.1:16384"
knowledge_url: "https://x/k"
upload_url: "https://x/u"
upload_key: "k"
hmac_secret: "s"
boards_dir: "../config/boards"
store_path: "../data/local.db"
"""


def test_load_resolves_paths_relative_to_config(tmp_path: Path):
    p = tmp_path / "app.yaml"
    p.write_text(_GOOD, encoding="utf-8")
    cfg = Config.load(p)
    assert cfg.boards_dir == tmp_path.parent / "config/boards"
    assert cfg.jitter_ms == (80, 260)


def test_load_validates_jitter(tmp_path: Path):
    p = tmp_path / "app.yaml"
    p.write_text(_GOOD + "\njitter_ms: [1]\n", encoding="utf-8")
    with pytest.raises(ValueError):
        Config.load(p)


def test_load_reports_missing_keys(tmp_path: Path):
    p = tmp_path / "app.yaml"
    p.write_text("adb_serial: x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="缺少字段"):
        Config.load(p)
