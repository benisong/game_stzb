# 率土之滨 敌情情报库 · 采集客户端 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个可在 Windows 上通过 ADB 自动翻同盟战报、截图、OCR/图标识别、本地批量校对并批量上传的采集客户端。

**Architecture:** 以接口隔离的分层组件编排——`CaptureSource`(ADB) → `Navigator`(板块状态机) → `TemplateParser` + `OcrEngine` + `IconMatcher` + `DictionaryRepository` → `ConfidenceScorer` → `LocalStore` → `ReviewQueue` → `Uploader`。`Collector` 只做编排。所有组件通过 `typing.Protocol` 注入，测试用 `tests/fakes.py` 中的假实现。

**Tech Stack:** Python 3.11、`typing.Protocol`、OpenCV(`opencv-python`)、PaddleOCR(`paddleocr`)、Flask、`requests`、PyYAML、`sqlite3`、pytest、ADB。

---

## 文件结构

```
C:\Users\beni3\claude\shuaitu-intel\
  pyproject.toml
  README.md
  config\
    app.example.yaml
    boards\
      attack.json
  client\
    __init__.py
    errors.py
    models.py
    interfaces.py
    config.py
    adb.py
    cards.py
    templates.py
    parsers\
      __init__.py
      base.py
      attack.py
    ocr.py
    icons.py
    dictionary.py
    confidence.py
    store.py
    review.py
    upload.py
    navigator.py
    collector.py
    cli.py
  tests\
    conftest.py
    fakes.py
    test_models.py
    test_adb.py
    test_cards.py
    test_parser.py
    test_ocr.py
    test_icons.py
    test_dictionary.py
    test_confidence.py
    test_store.py
    test_review.py
    test_upload.py
    test_navigator.py
    test_collector.py
```

职责边界：`models` 只放数据，`interfaces` 只放协议，`adb` 只碰设备，`cards` 只做卡片定位，`parsers` 每板块一个实现，`ocr`/`icons`/`dictionary` 各自单一能力，`store` 只做本地持久化，`review` 只做校对页，`upload` 只做上传，`navigator` 只做导航，`collector` 只编排，`cli` 只解析命令行。

---

## Task 1: 项目骨架、数据模型、接口、配置

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\pyproject.toml`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\__init__.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\errors.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\models.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\interfaces.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\config.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\config\app.example.yaml`
- Create: `C:\Users\beni3\claude\shuaitu-intel\.gitignore`
- Create: `C:\Users\beni3\claude\shuaitu-intel\tests\conftest.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\tests\fakes.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_models.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_config.py`

- [ ] **Step 1: 写失败测试 `tests/test_models.py`**

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_models.py -v`
Expected: FAIL，`ModuleNotFoundError: No module named 'client.models'`

- [ ] **Step 3: 写 `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "shuaitu-intel-client"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "opencv-python>=4.9",
    "numpy>=1.26",
    "paddleocr>=2.7,<3",
    "flask>=3.0",
    "requests>=2.31",
    "pyyaml>=6.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[project.scripts]
shuaitu-collect = "client.cli:main"

[tool.setuptools.packages.find]
include = ["client*"]

[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

- [ ] **Step 4: 写 `client/__init__.py`（空文件）**

```python
```

- [ ] **Step 5: 写 `client/errors.py`**

```python
class CollectorError(Exception):
    """采集流程内可预期的错误基类。"""


class DeviceOfflineError(CollectorError):
    """ADB 设备不可达。"""


class TemplateError(CollectorError):
    """模板缺失或格式错误。"""


class UploadError(CollectorError):
    """上传失败。"""


class DictionaryError(CollectorError):
    """词典同步或解析失败。"""
```

- [ ] **Step 6: 写 `client/models.py`**

```python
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
```

- [ ] **Step 7: 写 `client/interfaces.py`**

```python
from __future__ import annotations

from typing import TYPE_CHECKING, Callable, Protocol

import numpy as np

from client.models import (
    Frame,
    Knowledge,
    MatchResult,
    RawRecord,
    Record,
    TextResult,
)

if TYPE_CHECKING:
    from client.templates import BoardTemplate, EndMarker


class CaptureSource(Protocol):
    def screenshot(self) -> Frame: ...
    def tap(self, x: int, y: int) -> None: ...
    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int) -> None: ...


class Navigator(Protocol):
    def set_template(self, template: "BoardTemplate") -> None: ...
    def open_board(self, board: str) -> None: ...
    def advance(self) -> None: ...
    def at_end(self) -> bool: ...


class EndDetector(Protocol):
    def is_end(self, frame: Frame, marker: "EndMarker") -> bool: ...


class TemplateParser(Protocol):
    def parse(self, frame: Frame, template: "BoardTemplate") -> RawRecord: ...


class OcrEngine(Protocol):
    def recognize(self, image: np.ndarray) -> TextResult: ...


class IconMatcher(Protocol):
    def match(
        self, image: np.ndarray, candidates: list[tuple[str, np.ndarray]]
    ) -> MatchResult: ...


class DictionaryRepository(Protocol):
    def sync(self, version: int | None) -> Knowledge: ...
    def correct(self, text: str) -> str: ...
    def correct_general(self, text: str) -> str: ...
    def correct_skill(self, text: str) -> str: ...


class ConfidenceScorer(Protocol):
    def score(self, record: Record) -> float: ...


class LocalStore(Protocol):
    def save_batch(self, records: list[Record]) -> str: ...
    def pending_batches(self) -> list[str]: ...
    def load_batch(self, batch_id: str) -> list[Record]: ...
    def mark_uploaded(self, batch_id: str) -> None: ...


class Signer(Protocol):
    def sign(self, body: bytes) -> str: ...


class Uploader(Protocol):
    def upload(self, batch_id: str, records: list[Record]) -> None: ...


class ReviewQueue(Protocol):
    def enqueue(self, record: Record) -> None: ...
    def pending(self) -> list[Record]: ...
    def items(self) -> list[tuple[int, Record]]: ...
    def replace(self, index: int, record: Record) -> None: ...
    def remove(self, index: int) -> None: ...
    def merge(self, records: list[Record]) -> list[Record]: ...


Reviewer = Callable[[list[Record]], list[Record]]
```

> 模板的原型（`BoardTemplate`/`EndMarker`/`ScrollSpec`）由 Task 4 的 `client.templates` 提供，此处不重复定义，`TemplateParser` 以字符串前向引用它们。

- [ ] **Step 8: 写 `config/app.example.yaml`**

```yaml
adb_serial: "127.0.0.1:16384"
knowledge_url: "https://example.com/api/knowledge"
upload_url: "https://example.com/api/batch"
upload_key: "CHANGE_ME"
hmac_secret: "CHANGE_ME"
boards_dir: "boards"
store_path: "../data/local.db"
review_port: 8765
confidence_threshold: 0.75
review_timeout_seconds: 1800
max_cards_per_board: 300
jitter_ms: [80, 260]
```

- [ ] **Step 9: 写 `client/config.py`**

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Config:
    adb_serial: str
    knowledge_url: str
    upload_url: str
    upload_key: str
    hmac_secret: str
    boards_dir: Path
    store_path: Path
    review_port: int = 8765
    confidence_threshold: float = 0.75
    review_timeout_seconds: int = 1800
    max_cards_per_board: int = 300
    jitter_ms: tuple[int, int] = (80, 260)

    _REQUIRED = (
        "adb_serial", "knowledge_url", "upload_url", "upload_key",
        "hmac_secret", "boards_dir", "store_path",
    )

    @classmethod
    def load(cls, path: Path) -> "Config":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("配置根必须是映射")
        missing = [k for k in cls._REQUIRED if k not in data]
        if missing:
            raise ValueError(f"配置缺少字段: {', '.join(missing)}")
        jitter = data.get("jitter_ms", (80, 260))
        if (
            not isinstance(jitter, (list, tuple))
            or len(jitter) != 2
            or not all(isinstance(v, int) for v in jitter)
        ):
            raise ValueError("jitter_ms 必须是两个整数")
        base = path.parent

        def resolve(value: str) -> Path:
            p = Path(value)
            return p if p.is_absolute() else base / p

        return cls(
            adb_serial=data["adb_serial"],
            knowledge_url=data["knowledge_url"],
            upload_url=data["upload_url"],
            upload_key=data["upload_key"],
            hmac_secret=data["hmac_secret"],
            boards_dir=resolve(data["boards_dir"]),
            store_path=resolve(data["store_path"]),
            review_port=int(data.get("review_port", 8765)),
            confidence_threshold=float(data.get("confidence_threshold", 0.75)),
            review_timeout_seconds=int(data.get("review_timeout_seconds", 1800)),
            max_cards_per_board=int(data.get("max_cards_per_board", 300)),
            jitter_ms=(jitter[0], jitter[1]),
        )
```

- [ ] **Step 10: 写 `tests/conftest.py`**

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
```

- [ ] **Step 11: 写 `tests/fakes.py`**

```python
from __future__ import annotations

import numpy as np

from client.models import Frame, Knowledge, MatchResult, RawRecord, Record, TextResult


def make_frame(width: int = 1280, height: int = 720) -> Frame:
    img = np.full((height, width, 3), 255, dtype=np.uint8)
    return Frame(image=img, width=width, height=height)


class FakeCapture:
    def __init__(self, frames: list[Frame] | None = None) -> None:
        self.frames = frames or [make_frame()]
        self.index = 0
        self.taps: list[tuple[int, int]] = []
        self.swipes: list[tuple[int, int, int, int, int]] = []

    def screenshot(self) -> Frame:
        frame = self.frames[min(self.index, len(self.frames) - 1)]
        self.index += 1
        return frame

    def tap(self, x: int, y: int) -> None:
        self.taps.append((x, y))

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int) -> None:
        self.swipes.append((x1, y1, x2, y2, duration_ms))


class FakeOcr:
    def __init__(self, texts: dict[str, tuple[str, float]]) -> None:
        self.texts = texts

    def recognize(self, image: np.ndarray) -> TextResult:
        key = str(image.shape)
        text, conf = self.texts.get(key, ("", 0.0))
        return TextResult(text=text, confidence=conf)


class FakeIconMatcher:
    def __init__(self, label: str = "骑", confidence: float = 0.99) -> None:
        self.label = label
        self.confidence = confidence

    def match(self, image: np.ndarray, candidates) -> MatchResult:
        return MatchResult(label=self.label, confidence=self.confidence)


class FakeDictionary:
    def __init__(self, knowledge: Knowledge | None = None) -> None:
        self.knowledge = knowledge or Knowledge(version=1)
        self.corrections: dict[str, str] = {}

    def sync(self, version: int | None) -> Knowledge:
        return self.knowledge

    def correct(self, text: str) -> str:
        return self.corrections.get(text, text)

    def correct_general(self, text: str) -> str:
        return self.corrections.get(text, text)

    def correct_skill(self, text: str) -> str:
        return self.corrections.get(text, text)


class FakeStore:
    def __init__(self) -> None:
        self.batches: dict[str, list[Record]] = {}
        self.uploaded: set[str] = set()

    def save_batch(self, records: list[Record]) -> str:
        batch_id = f"b{len(self.batches) + 1}"
        self.batches[batch_id] = records
        return batch_id

    def pending_batches(self) -> list[str]:
        return [b for b in self.batches if b not in self.uploaded]

    def load_batch(self, batch_id: str) -> list[Record]:
        return self.batches[batch_id]

    def mark_uploaded(self, batch_id: str) -> None:
        self.uploaded.add(batch_id)


class FakeSigner:
    def sign(self, body: bytes) -> str:
        return "sig"


class FakeUploader:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def upload(self, batch_id: str, records: list[Record]) -> None:
        self.sent.append(batch_id)


class FakeParser:
    def __init__(self, records: list[RawRecord]) -> None:
        self.records = records

    def parse(self, frame: Frame, template) -> RawRecord:
        return self.records.pop(0)
```

- [ ] **Step 11b: 写 `.gitignore`**

```gitignore
__pycache__/
*.pyc
.venv/
.pytest_cache/
*.egg-info/
data/
```

- [ ] **Step 11c: 写 `tests/test_config.py`**

```python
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
```

- [ ] **Step 12: 运行测试确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_models.py tests/test_config.py -v`
Expected: PASS（6 passed）

- [ ] **Step 13: 提交**

```bash
git -C "C:\Users\beni3\claude\shuaitu-intel" rm -r --cached client/__pycache__ tests/__pycache__ 2>$null
git -C "C:\Users\beni3\claude\shuaitu-intel" add .gitignore pyproject.toml config/app.example.yaml client tests
git -C "C:\Users\beni3\claude\shuaitu-intel" commit -m "feat: 客户端骨架、数据模型、接口与配置"
```

- [ ] **Step 14: 验证可安装**

Run: `.venv\Scripts\python.exe -m pip install -e . --no-deps -q`
Expected: 成功（无 "Multiple top-level packages" 错误）

---

## Task 2: ADB 采集源

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\adb.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_adb.py`

- [ ] **Step 1: 写失败测试 `tests/test_adb.py`**

```python
import numpy as np
from client.adb import AdbCapture
from client.errors import DeviceOfflineError

PNG_1x1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63f8cfc000000301010018dd8db00000000049454e44ae426082"
)


class FakeRunner:
    def __init__(self, out: bytes = PNG_1x1, fail: bool = False) -> None:
        self.out = out
        self.fail = fail
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> bytes:
        self.calls.append(args)
        if self.fail:
            raise DeviceOfflineError("offline")
        return self.out


def test_screenshot_decodes_png():
    runner = FakeRunner()
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    frame = cap.screenshot()
    assert frame.width == 1
    assert frame.height == 1
    assert isinstance(frame.image, np.ndarray)
    assert runner.calls[0] == ["-s", "127.0.0.1:16384", "exec-out", "screencap", "-p"]


def test_tap_builds_input_command():
    runner = FakeRunner()
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    cap.tap(100, 200)
    assert runner.calls[-1] == [
        "-s", "127.0.0.1:16384", "shell", "input", "tap", "100", "200",
    ]


def test_swipe_builds_input_command_with_duration():
    runner = FakeRunner()
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    cap.swipe(1, 2, 3, 4, 250)
    assert runner.calls[-1] == [
        "-s", "127.0.0.1:16384", "shell", "input", "swipe", "1", "2", "3", "4", "250",
    ]


def test_offline_raises():
    runner = FakeRunner(fail=True)
    cap = AdbCapture("127.0.0.1:16384", runner=runner)
    try:
        cap.screenshot()
        assert False, "should raise"
    except DeviceOfflineError:
        pass
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_adb.py -v`
Expected: FAIL，`ModuleNotFoundError: No module named 'client.adb'`

- [ ] **Step 3: 写 `client/adb.py`**

```python
from __future__ import annotations

import subprocess
from typing import Callable

import cv2
import numpy as np

from client.errors import DeviceOfflineError
from client.models import Frame

AdbRunner = Callable[[list[str]], bytes]


def _default_runner(args: list[str]) -> bytes:
    try:
        proc = subprocess.run(
            ["adb", *args], capture_output=True, check=False, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DeviceOfflineError(str(exc)) from exc
    if proc.returncode != 0:
        raise DeviceOfflineError(proc.stderr.decode("utf-8", "ignore"))
    return proc.stdout


class AdbCapture:
    def __init__(self, serial: str, runner: AdbRunner | None = None) -> None:
        self.serial = serial
        self._run = runner or _default_runner

    def _device(self, *args: str) -> bytes:
        return self._run(["-s", self.serial, *args])

    def screenshot(self) -> Frame:
        raw = self._device("exec-out", "screencap", "-p")
        arr = np.frombuffer(raw, dtype=np.uint8)
        image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if image is None:
            raise DeviceOfflineError("截图解码失败")
        h, w = image.shape[:2]
        return Frame(image=image, width=w, height=h)

    def tap(self, x: int, y: int) -> None:
        self._device("shell", "input", "tap", str(x), str(y))

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int) -> None:
        self._device(
            "shell", "input", "swipe",
            str(x1), str(y1), str(x2), str(y2), str(duration_ms),
        )
```

- [ ] **Step 4: 运行确认通过**

Run: `pytest tests/test_adb.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: 提交**

```bash
git add client/adb.py tests/test_adb.py
git commit -m "feat: ADB 截图与输入采集源"
```

---

## Task 3: 战报卡片定位

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\cards.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_cards.py`

- [ ] **Step 1: 写失败测试 `tests/test_cards.py`**

```python
import numpy as np
from client.cards import detect_cards


def test_detects_two_light_cards_on_dark_background():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    img[50:250, 100:1180] = 245
    img[300:500, 100:1180] = 245
    boxes = detect_cards(img)
    assert len(boxes) == 2
    x, y, w, h = boxes[0]
    assert 90 <= x <= 110
    assert 40 <= y <= 60
    assert w > 1000


def test_blank_returns_empty():
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    assert detect_cards(img) == []
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_cards.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/cards.py`**

```python
from __future__ import annotations

import cv2
import numpy as np


def detect_cards(
    image: np.ndarray,
    min_area_ratio: float = 0.04,
    min_width_ratio: float = 0.6,
) -> list[tuple[int, int, int, int]]:
    h, w = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 40, 120)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 5))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    boxes: list[tuple[int, int, int, int]] = []
    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        if cw < w * min_width_ratio:
            continue
        if (cw * ch) < (w * h) * min_area_ratio:
            continue
        boxes.append((x, y, cw, ch))
    boxes.sort(key=lambda b: b[1])
    return boxes
```

- [ ] **Step 4: 运行确认通过**

Run: `pytest tests/test_cards.py -v`
Expected: PASS（2 passed）

- [ ] **Step 5: 提交**

```bash
git add client/cards.py tests/test_cards.py
git commit -m "feat: 战报卡片轮廓定位"
```

---

## Task 4: 模板模型、加载与攻击板块解析器

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\templates.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\parsers\__init__.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\parsers\base.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\parsers\attack.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\config\boards\attack.json`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_parser.py`

- [ ] **Step 1: 写失败测试 `tests/test_parser.py`**

```python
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
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_parser.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/templates.py`**

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from client.errors import TemplateError

Region = tuple[float, float, float, float]


@dataclass(frozen=True)
class EndMarker:
    region: Region
    template: str
    threshold: float


@dataclass(frozen=True)
class ScrollSpec:
    x: float
    y1: float
    y2: float
    duration_ms: int


@dataclass(frozen=True)
class BoardTemplate:
    board: str
    fields: dict[str, Region]
    icon_regions: dict[str, Region]
    end_marker: EndMarker
    scroll: ScrollSpec


def _region(value: list[float]) -> Region:
    if len(value) != 4:
        raise TemplateError("区域必须为 [x,y,w,h]")
    x, y, w, h = (float(v) for v in value)
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.0 < w <= 1.0 and 0.0 < h <= 1.0):
        raise TemplateError("区域必须落在 [0,1] 且宽高为正")
    return (x, y, w, h)


def load_template(path: Path) -> BoardTemplate:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TemplateError("模板根必须是对象")
        end = data["end_marker"]
        scroll = data["scroll"]
        return BoardTemplate(
            board=data["board"],
            fields={k: _region(v) for k, v in data["fields"].items()},
            icon_regions={k: _region(v) for k, v in data["icon_regions"].items()},
            end_marker=EndMarker(
                region=_region(end["region"]),
                template=end["template"],
                threshold=float(end["threshold"]),
            ),
            scroll=ScrollSpec(
                x=float(scroll["x"]),
                y1=float(scroll["y1"]),
                y2=float(scroll["y2"]),
                duration_ms=int(scroll["duration_ms"]),
            ),
        )
    except TemplateError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, OSError) as exc:
        raise TemplateError(f"模板格式错误: {exc}") from exc
```

- [ ] **Step 4: 写 `client/parsers/__init__.py`（空文件）**

```python
```

- [ ] **Step 5: 写 `client/parsers/base.py`**

```python
from __future__ import annotations

import numpy as np

from client.interfaces import IconMatcher, OcrEngine
from client.models import Frame, MatchResult, RawRecord, TextResult
from client.templates import BoardTemplate, Region


class BaseParser:
    board = "base"

    def __init__(
        self,
        template: BoardTemplate,
        ocr: OcrEngine,
        icons: IconMatcher | None,
        icon_candidates: list[tuple[str, np.ndarray]] | None = None,
    ) -> None:
        self.template = template
        self.ocr = ocr
        self.icons = icons
        self.icon_candidates = icon_candidates or []

    @staticmethod
    def crop(image: np.ndarray, region: Region) -> np.ndarray:
        h, w = image.shape[:2]
        x, y, rw, rh = region
        x0 = max(0, int(x * w))
        y0 = max(0, int(y * h))
        x1 = min(w, x0 + max(1, int(rw * w)))
        y1 = min(h, y0 + max(1, int(rh * h)))
        return image[y0:y1, x0:x1]

    def parse(self, frame: Frame, template: BoardTemplate) -> RawRecord:
        fields: dict[str, TextResult] = {}
        for name, region in template.fields.items():
            fields[name] = self.ocr.recognize(self.crop(frame.image, region))
        icons: dict[str, MatchResult] = {}
        for name, region in template.icon_regions.items():
            if self.icons is None:
                icons[name] = MatchResult(label="", confidence=0.0)
            else:
                icons[name] = self.icons.match(
                    self.crop(frame.image, region), self.icon_candidates
                )
        return RawRecord(
            board=template.board,
            fields=fields,
            icons=icons,
            card_image=frame.image,
        )
```

- [ ] **Step 6: 写 `client/parsers/attack.py`**

```python
from __future__ import annotations

from client.parsers.base import BaseParser


class AttackParser(BaseParser):
    board = "attack"
```

- [ ] **Step 7: 写 `config/boards/attack.json`**

```json
{
  "board": "attack",
  "fields": {
    "attacker": [0.05, 0.12, 0.28, 0.05],
    "defender": [0.05, 0.20, 0.28, 0.05],
    "alliance": [0.05, 0.28, 0.28, 0.05],
    "coord": [0.05, 0.36, 0.28, 0.05],
    "general_1": [0.06, 0.46, 0.09, 0.10],
    "general_2": [0.17, 0.46, 0.09, 0.10],
    "general_3": [0.28, 0.46, 0.09, 0.10],
    "skill_1": [0.06, 0.58, 0.09, 0.05],
    "skill_2": [0.17, 0.58, 0.09, 0.05],
    "occurred_at": [0.55, 0.12, 0.20, 0.05],
    "result": [0.55, 0.20, 0.10, 0.05],
    "casualties": [0.55, 0.28, 0.10, 0.05]
  },
  "icon_regions": {
    "troop_1": [0.06, 0.42, 0.05, 0.05],
    "troop_2": [0.17, 0.42, 0.05, 0.05],
    "troop_3": [0.28, 0.42, 0.05, 0.05]
  },
  "end_marker": {
    "region": [0.35, 0.90, 0.30, 0.06],
    "template": "end.png",
    "threshold": 0.9
  },
  "scroll": {"x": 0.5, "y1": 0.80, "y2": 0.30, "duration_ms": 300}
}
```

- [ ] **Step 8: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_parser.py -v`
Expected: PASS（7 passed）

- [ ] **Step 9: 提交**

```bash
git add client/templates.py client/parsers config/boards/attack.json tests/test_parser.py
git commit -m "feat: 模板加载与攻击板块解析器"
```

---

## Task 5: PaddleOCR 引擎封装

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\ocr.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_ocr.py`

- [ ] **Step 1: 写失败测试 `tests/test_ocr.py`**

```python
import numpy as np
from client.ocr import PaddleOcrEngine


class FakePaddle:
    def __init__(self, result):
        self.result = result
        self.seen = None

    def ocr(self, image, cls=True):
        self.seen = image
        return self.result


def test_empty_result_returns_zero_confidence():
    engine = PaddleOcrEngine(backend=FakePaddle([[]]))
    res = engine.recognize(np.zeros((10, 10, 3), dtype=np.uint8))
    assert res.text == ""
    assert res.confidence == 0.0


def test_joins_lines_and_averages_confidence():
    backend = FakePaddle([[[None, ("张三", 0.8)]], [[None, ("李四", 0.6)]]])
    engine = PaddleOcrEngine(backend=backend)
    res = engine.recognize(np.zeros((10, 10, 3), dtype=np.uint8))
    assert res.text == "张三李四"
    assert abs(res.confidence - 0.7) < 1e-6


def test_none_result_returns_zero_confidence():
    engine = PaddleOcrEngine(backend=FakePaddle(None))
    res = engine.recognize(np.zeros((10, 10, 3), dtype=np.uint8))
    assert res.text == ""
    assert res.confidence == 0.0


def test_malformed_entries_are_skipped():
    backend = FakePaddle([None, [None], [[None, "bad"], [None, ("ok", 0.5)]]])
    engine = PaddleOcrEngine(backend=backend)
    res = engine.recognize(np.zeros((10, 10, 3), dtype=np.uint8))
    assert res.text == "ok"
    assert res.confidence == 0.5


def test_image_reaches_backend():
    image = np.zeros((10, 10, 3), dtype=np.uint8)
    backend = FakePaddle([])
    engine = PaddleOcrEngine(backend=backend)
    engine.recognize(image)
    assert backend.seen is image
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_ocr.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/ocr.py`**

```python
from __future__ import annotations

from typing import Any

import numpy as np

from client.models import TextResult


class PaddleOcrEngine:
    def __init__(self, backend: Any | None = None) -> None:
        if backend is None:
            from paddleocr import PaddleOCR

            backend = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
        self._backend = backend

    def recognize(self, image: np.ndarray) -> TextResult:
        """识别单个字段区域。

        约定：字段区域通常单行；若出现多行，直接拼接（不加分隔符）。
        后端返回结构异常的行/项会被跳过，不影响其余识别结果。
        """
        result = self._backend.ocr(image, cls=True) or []
        texts: list[str] = []
        confidences: list[float] = []
        for line in result:
            if not line:
                continue
            for item in line:
                if not item or len(item) < 2:
                    continue
                value = item[1]
                if not isinstance(value, (list, tuple)) or len(value) < 2:
                    continue
                text, conf = value
                texts.append(str(text))
                confidences.append(float(conf))
        if not texts:
            return TextResult(text="", confidence=0.0)
        return TextResult(
            text="".join(texts),
            confidence=sum(confidences) / len(confidences),
        )
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_ocr.py -v`
Expected: PASS（5 passed）

- [ ] **Step 5: 提交**

```bash
git add client/ocr.py tests/test_ocr.py
git commit -m "feat: PaddleOCR 引擎封装"
```

---

## Task 6: 兵种图标模板匹配

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\icons.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_icons.py`

- [ ] **Step 1: 写失败测试 `tests/test_icons.py`**

```python
import numpy as np
from client.icons import OpenCvIconMatcher


def _patch(color: int) -> np.ndarray:
    img = np.zeros((40, 40, 3), dtype=np.uint8)
    img[10:30, 10:30] = color
    return img


def test_matches_identical_template():
    target = _patch(200)
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("骑", target.copy()), ("弓", _patch(50))])
    assert res.label == "骑"
    assert res.confidence > 0.9


def test_no_candidates_returns_empty():
    matcher = OpenCvIconMatcher()
    res = matcher.match(_patch(10), [])
    assert res.label == ""
    assert res.confidence == 0.0


def test_picks_structurally_closest_independent_of_order():
    target = _patch(200)
    other = np.zeros((40, 40, 3), dtype=np.uint8)
    other[2:8, 2:8] = 200
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("弓", other), ("骑", target.copy())])
    assert res.label == "骑"


def test_grayscale_candidate_is_accepted():
    target = _patch(200)
    gray = np.zeros((40, 40), dtype=np.uint8)
    gray[10:30, 10:30] = 200
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("骑", gray)])
    assert res.label == "骑"


def test_oversized_template_is_resized():
    target = _patch(200)
    big = np.zeros((200, 200, 3), dtype=np.uint8)
    big[50:150, 50:150] = 200
    matcher = OpenCvIconMatcher()
    res = matcher.match(target, [("骑", big)])
    assert res.label == "骑"


def test_below_min_confidence_returns_empty():
    target = _patch(200)
    matcher = OpenCvIconMatcher(min_confidence=1.01)
    res = matcher.match(target, [("骑", target.copy())])
    assert res.label == ""
    assert res.confidence == 0.0


def test_empty_image_returns_empty():
    matcher = OpenCvIconMatcher()
    res = matcher.match(np.zeros((0, 0, 3), dtype=np.uint8), [("骑", _patch(200))])
    assert res.label == ""
    assert res.confidence == 0.0
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_icons.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/icons.py`**

```python
from __future__ import annotations

import cv2
import numpy as np

from client.models import MatchResult


class OpenCvIconMatcher:
    def __init__(
        self, method: int = cv2.TM_CCOEFF_NORMED, min_confidence: float = 0.5
    ) -> None:
        self._method = method
        self._min_confidence = min_confidence

    @staticmethod
    def _gray(image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return image
        if image.shape[2] == 4:
            return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def match(
        self, image: np.ndarray, candidates: list[tuple[str, np.ndarray]]
    ) -> MatchResult:
        if image is None or image.size == 0:
            return MatchResult(label="", confidence=0.0)
        target = self._gray(image)
        ih, iw = target.shape[:2]
        best_label = ""
        best_score = 0.0
        for label, templ in candidates:
            if templ is None or templ.size == 0:
                continue
            tpl = self._gray(templ)
            th, tw = tpl.shape[:2]
            if th > ih or tw > iw:
                scale = min(ih / th, iw / tw)
                tpl = cv2.resize(
                    tpl, (max(1, int(tw * scale)), max(1, int(th * scale)))
                )
            result = cv2.matchTemplate(target, tpl, self._method)
            score = float(result.max())
            if score != score:
                continue
            if score > best_score:
                best_label = label
                best_score = score
        if best_score < self._min_confidence:
            return MatchResult(label="", confidence=0.0)
        return MatchResult(label=best_label, confidence=best_score)
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_icons.py -v`
Expected: PASS（7 passed）

- [ ] **Step 5: 提交**

```bash
git add client/icons.py tests/test_icons.py
git commit -m "feat: OpenCV 图标模板匹配"
```

---

## Task 7: 词典同步与模糊纠正

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\dictionary.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_dictionary.py`

- [ ] **Step 1: 写失败测试 `tests/test_dictionary.py`**

```python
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
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_dictionary.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/dictionary.py`**

```python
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
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_dictionary.py -v`
Expected: PASS（11 passed）

- [ ] **Step 5: 提交**

```bash
git add client/dictionary.py tests/test_dictionary.py
git commit -m "feat: 词典同步与模糊纠正"
```

---

## Task 8: 置信度评分

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\confidence.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_confidence.py`

- [ ] **Step 1: 写失败测试 `tests/test_confidence.py`**

```python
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
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_confidence.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/confidence.py`**

```python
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
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_confidence.py -v`
Expected: PASS（3 passed）

- [ ] **Step 5: 提交**

```bash
git add client/confidence.py tests/test_confidence.py
git commit -m "feat: 字段置信度评分"
```

---

## Task 9: 本地存储与去重

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\store.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_store.py`

- [ ] **Step 1: 写失败测试 `tests/test_store.py`**

```python
from pathlib import Path
from client.models import Record
from client.store import SqliteLocalStore, record_signature


def _record(attacker="张三", defender="李四") -> Record:
    return Record(
        board="attack", attacker=attacker, defender=defender, alliance="同盟",
        coord="(1,2)", generals=["甲", "乙", "丙"], troop_types=["骑", "步", "弓"],
        skills=["战法1", "战法2"], occurred_at="2026-12-05 10:00",
        result="胜", casualties="100",
    )


def test_signature_stable():
    assert record_signature(_record()) == record_signature(_record())


def test_signature_changes_with_content():
    assert record_signature(_record()) != record_signature(_record(defender="王五"))


def test_save_dedupes_and_persists(tmp_path: Path):
    store = SqliteLocalStore(tmp_path / "local.db")
    batch_id = store.save_batch([_record(), _record(defender="王五"), _record()])
    loaded = store.load_batch(batch_id)
    assert len(loaded) == 2


def test_mark_uploaded_removes_from_pending(tmp_path: Path):
    store = SqliteLocalStore(tmp_path / "local.db")
    batch_id = store.save_batch([_record()])
    assert batch_id in store.pending_batches()
    store.mark_uploaded(batch_id)
    assert batch_id not in store.pending_batches()


def test_pending_batches_persist_across_reopen(tmp_path: Path):
    db = tmp_path / "local.db"
    store = SqliteLocalStore(db)
    batch_id = store.save_batch([_record()])
    store.close()
    reopened = SqliteLocalStore(db)
    assert batch_id in reopened.pending_batches()
    reopened.close()


def test_context_manager_closes_store(tmp_path: Path):
    db = tmp_path / "local.db"
    with SqliteLocalStore(db) as store:
        batch_id = store.save_batch([_record()])
    with SqliteLocalStore(db) as reopened:
        assert batch_id in reopened.pending_batches()


def test_saved_record_has_signature_and_roundtrips(tmp_path: Path):
    store = SqliteLocalStore(tmp_path / "local.db")
    record = _record()
    batch_id = store.save_batch([record])
    assert record.signature
    loaded = store.load_batch(batch_id)[0]
    assert loaded.signature == record.signature
    assert loaded.defender == record.defender
    store.close()


def test_pending_batches_fifo(tmp_path: Path):
    store = SqliteLocalStore(tmp_path / "local.db")
    first = store.save_batch([_record()])
    second = store.save_batch([_record(defender="王五")])
    assert store.pending_batches() == [first, second]
    store.close()
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_store.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/store.py`**

```python
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from dataclasses import fields
from pathlib import Path

from client.models import Record

_META_FIELDS = ("confidence", "low_confidence", "signature")


def record_signature(record: Record) -> str:
    payload = {
        field.name: getattr(record, field.name)
        for field in fields(Record)
        if field.name not in _META_FIELDS
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class SqliteLocalStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path))
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS records (
                batch_id TEXT, signature TEXT, payload TEXT, uploaded INTEGER DEFAULT 0,
                PRIMARY KEY (batch_id, signature)
            )
            """
        )
        self._conn.commit()

    def save_batch(self, records: list[Record]) -> str:
        batch_id = uuid.uuid4().hex
        with self._conn:
            for record in records:
                signature = record_signature(record)
                record.signature = signature
                self._conn.execute(
                    "INSERT OR IGNORE INTO records "
                    "(batch_id, signature, payload) VALUES (?,?,?)",
                    (
                        batch_id,
                        signature,
                        json.dumps(record.to_dict(), ensure_ascii=False),
                    ),
                )
        return batch_id

    def pending_batches(self) -> list[str]:
        rows = self._conn.execute(
            "SELECT batch_id FROM records WHERE uploaded = 0 "
            "GROUP BY batch_id ORDER BY MIN(rowid)"
        ).fetchall()
        return [r[0] for r in rows]

    def load_batch(self, batch_id: str) -> list[Record]:
        rows = self._conn.execute(
            "SELECT payload FROM records WHERE batch_id = ?", (batch_id,)
        ).fetchall()
        out: list[Record] = []
        for (payload,) in rows:
            data = json.loads(payload)
            out.append(Record(**data))
        return out

    def mark_uploaded(self, batch_id: str) -> None:
        self._conn.execute(
            "UPDATE records SET uploaded = 1 WHERE batch_id = ?", (batch_id,)
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "SqliteLocalStore":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_store.py -v`
Expected: PASS（8 passed）

- [ ] **Step 5: 提交**

```bash
git add client/store.py tests/test_store.py
git commit -m "feat: SQLite 本地存储与批内去重"
```

---

## Task 10: 校对队列与本地校对页

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\review.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_review.py`

- [ ] **Step 1: 写失败测试 `tests/test_review.py`**

```python
import copy

from client.models import Record
from client.review import MemoryReviewQueue, create_app


def _record(defender="李四") -> Record:
    return Record(
        board="attack", attacker="张三", defender=defender, alliance="同盟",
        coord="(1,2)", generals=["甲"], troop_types=["骑"],
        skills=["战法1"], occurred_at="2026-12-05 10:00", result="胜", casualties="1",
    )


def test_queue_enqueue_pending_replace_remove():
    q = MemoryReviewQueue()
    q.enqueue(_record())
    assert len(q.pending()) == 1
    q.replace(0, _record(defender="王五"))
    assert q.pending()[0].defender == "王五"
    q.remove(0)
    assert q.pending() == []


def test_merge_applies_edits_and_drops():
    q = MemoryReviewQueue()
    first = _record("李四")
    second = _record("王五")
    q.enqueue(first)
    q.enqueue(second)
    q.replace(0, _record("赵六"))
    q.remove(1)
    merged = q.merge([first, second])
    assert len(merged) == 1
    assert merged[0].defender == "赵六"


def test_merge_works_with_copied_records():
    q = MemoryReviewQueue()
    first = _record("李四")
    q.enqueue(first)
    q.replace(0, _record("赵六"))
    merged = q.merge([copy.deepcopy(first)])
    assert merged[0].defender == "赵六"


def test_out_of_range_drop_is_noop():
    q = MemoryReviewQueue()
    q.enqueue(_record())
    q.remove(99)
    assert len(q.pending()) == 1


def test_review_page_lists_pending_and_edits():
    q = MemoryReviewQueue()
    q.enqueue(_record())
    app = create_app(q)
    client = app.test_client()
    page = client.get("/")
    assert "李四" in page.get_data(as_text=True)
    resp = client.post("/edit/0", data={"defender": "王五", "generals": "甲,乙"})
    assert resp.status_code == 302
    assert q.pending()[0].defender == "王五"
    assert q.pending()[0].generals == ["甲", "乙"]
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_review.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/review.py`**

```python
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

from flask import Flask, redirect, render_template_string, request

from client.models import Record

_SCALAR_FIELDS = (
    "attacker", "defender", "alliance", "coord",
    "occurred_at", "result", "casualties",
)
_LIST_FIELDS = ("generals", "troop_types", "skills")

_PAGE = """
<!doctype html>
<title>校对队列</title>
<h1>待校对 ({{ items|length }})</h1>
{% for i, r in items %}
<form method="post" action="/edit/{{ i }}">
  <fieldset>
    <legend>#{{ i }} {{ r.board }} conf={{ '%.2f' % r.confidence }}</legend>
    {% for f in scalar_fields %}
      <label>{{ f }} <input name="{{ f }}" value="{{ r[f] }}"></label>
    {% endfor %}
    {% for f in list_fields %}
      <label>{{ f }} <input name="{{ f }}" value="{{ r[f]|join(',') }}"></label>
    {% endfor %}
    <button type="submit">保存</button>
  </fieldset>
</form>
<form method="post" action="/drop/{{ i }}"><button>删除</button></form>
{% endfor %}
"""


@dataclass
class _Entry:
    original: Record
    current: Record
    dropped: bool = False


def _record_key(record: Record) -> tuple:
    return (
        record.board, record.attacker, record.defender, record.alliance,
        record.coord, tuple(record.generals), tuple(record.troop_types),
        tuple(record.skills), record.occurred_at, record.result,
        record.casualties,
    )


class MemoryReviewQueue:
    def __init__(self) -> None:
        self._entries: list[_Entry] = []

    def enqueue(self, record: Record) -> None:
        self._entries.append(_Entry(original=record, current=record))

    def pending(self) -> list[Record]:
        return [e.current for e in self._entries if not e.dropped]

    def items(self) -> list[tuple[int, Record]]:
        return [
            (i, e.current)
            for i, e in enumerate(self._entries)
            if not e.dropped
        ]

    def replace(self, index: int, record: Record) -> None:
        if 0 <= index < len(self._entries):
            self._entries[index].current = record

    def remove(self, index: int) -> None:
        if 0 <= index < len(self._entries):
            self._entries[index].dropped = True

    def merge(self, records: list[Record]) -> list[Record]:
        by_original = {_record_key(e.original): e for e in self._entries}
        merged: list[Record] = []
        for record in records:
            entry = by_original.get(_record_key(record))
            if entry is None:
                merged.append(record)
            elif not entry.dropped:
                merged.append(entry.current)
        return merged


def create_app(queue: MemoryReviewQueue) -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index():
        items = [(i, asdict(record)) for i, record in queue.items()]
        return render_template_string(
            _PAGE,
            items=items,
            scalar_fields=_SCALAR_FIELDS,
            list_fields=_LIST_FIELDS,
        )

    @app.post("/edit/<int:index>")
    def edit(index: int):
        base = next((r for i, r in queue.items() if i == index), None)
        if base is None:
            return redirect("/")
        changes = {}
        for field in _SCALAR_FIELDS:
            value = request.form.get(field)
            if value is not None:
                changes[field] = value
        for field in _LIST_FIELDS:
            raw = request.form.get(field)
            if raw is not None:
                changes[field] = [v.strip() for v in raw.split(",") if v.strip()]
        queue.replace(index, replace(base, **changes))
        return redirect("/")

    @app.post("/drop/<int:index>")
    def drop(index: int):
        queue.remove(index)
        return redirect("/")

    return app
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_review.py -v`
Expected: PASS（5 passed）

- [ ] **Step 5: 提交**

```bash
git add client/review.py tests/test_review.py
git commit -m "feat: 本地校对队列与校对页"
```

---

## Task 11: HMAC 签名与 HTTP 上传

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\upload.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_upload.py`

- [ ] **Step 1: 写失败测试 `tests/test_upload.py`**

```python
import hashlib
import hmac
import json

import pytest
import requests

from client.errors import UploadError
from client.models import Record
from client.upload import HmacSigner, HttpUploader


class FakeResponse:
    status_code = 200

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self):
        self.posts = []

    def post(self, url, data=None, headers=None, timeout=None):
        self.posts.append((url, data, headers))
        return FakeResponse()


def _record():
    return Record(
        board="attack", attacker="a", defender="b", alliance="c", coord="d",
        generals=[], troop_types=[], skills=[], occurred_at="e", result="f", casualties="g",
    )


def test_signer_matches_hmac():
    signer = HmacSigner("secret")
    body = b"hello"
    expected = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    assert signer.sign(body) == expected


def test_upload_posts_batch_with_signature():
    session = FakeSession()
    uploader = HttpUploader(
        "https://x/api/batch", "key", HmacSigner("secret"), session=session
    )
    uploader.upload("b1", [_record()])
    url, data, headers = session.posts[0]
    assert url == "https://x/api/batch"
    assert headers["X-Upload-Key"] == "key"
    assert headers["X-Signature"] == hmac.new(
        b"secret", data, hashlib.sha256
    ).hexdigest()
    body = json.loads(data)
    assert body["batch_id"] == "b1"
    assert body["reports"][0]["attacker"] == "a"


def test_empty_batch_does_not_post():
    session = FakeSession()
    uploader = HttpUploader(
        "https://x/api/batch", "key", HmacSigner("secret"), session=session
    )
    uploader.upload("b1", [])
    assert session.posts == []


class BoomSession:
    def post(self, url, data=None, headers=None, timeout=None):
        raise requests.RequestException("down")


def test_upload_error_wrapped_as_upload_error():
    uploader = HttpUploader(
        "https://x", "key", HmacSigner("secret"), session=BoomSession()
    )
    with pytest.raises(UploadError):
        uploader.upload("b1", [_record()])
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_upload.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/upload.py`**

```python
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import requests

from client.errors import UploadError
from client.models import Record


class HmacSigner:
    def __init__(self, secret: str) -> None:
        self._secret = secret.encode("utf-8")

    def sign(self, body: bytes) -> str:
        return hmac.new(self._secret, body, hashlib.sha256).hexdigest()


class HttpUploader:
    def __init__(
        self, url: str, upload_key: str, signer: Any, session: Any | None = None
    ) -> None:
        self._url = url
        self._key = upload_key
        self._signer = signer
        self._session = session or requests.Session()

    def upload(self, batch_id: str, records: list[Record]) -> None:
        if not records:
            return
        payload = {
            "batch_id": batch_id,
            "reports": [r.to_dict() for r in records],
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Upload-Key": self._key,
            "X-Signature": self._signer.sign(body),
        }
        try:
            resp = self._session.post(
                self._url, data=body, headers=headers, timeout=60
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise UploadError(f"上传失败: {exc}") from exc

    def close(self) -> None:
        self._session.close()
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_upload.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: 提交**

```bash
git add client/upload.py tests/test_upload.py
git commit -m "feat: HMAC 签名与批量上传"
```

---

## Task 12: 导航与到底检测

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\navigator.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_navigator.py`

- [ ] **Step 1: 写失败测试 `tests/test_navigator.py`**

```python
import numpy as np
from client.navigator import TapNavigator
from client.templates import BoardTemplate, EndMarker, ScrollSpec

TEMPLATE = BoardTemplate(
    board="attack",
    fields={},
    icon_regions={},
    end_marker=EndMarker(region=(0.4, 0.9, 0.2, 0.1), template="end.png", threshold=0.9),
    scroll=ScrollSpec(x=0.5, y1=0.8, y2=0.3, duration_ms=200),
)


class FakeCapture:
    def __init__(self):
        self.taps = []
        self.swipes = []
        self.shots = 0

    def screenshot(self):
        from client.models import Frame
        self.shots += 1
        return Frame(np.zeros((100, 100, 3), dtype=np.uint8), 100, 100)

    def tap(self, x, y):
        self.taps.append((x, y))

    def swipe(self, x1, y1, x2, y2, ms):
        self.swipes.append((x1, y1, x2, y2, ms))


class FakeEndDetector:
    def __init__(self, results):
        self.results = list(results)

    def is_end(self, frame, marker):
        return self.results.pop(0)


class RecordingSleeper:
    def __init__(self):
        self.calls = []

    def __call__(self, seconds):
        self.calls.append(seconds)


def test_open_board_taps_entries_in_order():
    cap = FakeCapture()
    sleeper = RecordingSleeper()
    nav = TapNavigator(
        cap, {"attack": [(10, 20), (30, 40)]}, FakeEndDetector([]), sleeper=sleeper
    )
    nav.open_board("attack")
    assert cap.taps == [(10, 20), (30, 40)]
    assert sleeper.calls == [0.4]


def test_advance_swipes_using_template():
    cap = FakeCapture()
    sleeper = RecordingSleeper()
    nav = TapNavigator(cap, {}, FakeEndDetector([]), sleeper=sleeper)
    nav.set_template(TEMPLATE)
    nav.advance()
    assert cap.swipes == [(50, 80, 50, 30, 200)]
    assert sleeper.calls == [0.5]


def test_at_end_delegates_to_detector():
    cap = FakeCapture()
    nav = TapNavigator(cap, {}, FakeEndDetector([False, True]), sleeper=lambda s: None)
    nav.set_template(TEMPLATE)
    assert nav.at_end() is False
    assert nav.at_end() is True


def test_at_end_takes_fresh_screenshot_after_advance():
    cap = FakeCapture()
    nav = TapNavigator(cap, {}, FakeEndDetector([True]), sleeper=lambda s: None)
    nav.set_template(TEMPLATE)
    nav.advance()
    assert cap.shots == 1
    nav.at_end()
    assert cap.shots == 2
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_navigator.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/navigator.py`**

```python
from __future__ import annotations

import time
from typing import Callable

from client.interfaces import CaptureSource, EndDetector
from client.templates import BoardTemplate


class TapNavigator:
    def __init__(
        self,
        capture: CaptureSource,
        entries: dict[str, list[tuple[int, int]]],
        end_detector: EndDetector,
        settle_seconds: float = 0.5,
        tap_settle_seconds: float = 0.4,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self._capture = capture
        self._entries = entries
        self._end_detector = end_detector
        self._settle_seconds = settle_seconds
        self._tap_settle_seconds = tap_settle_seconds
        self._sleep = sleeper
        self._template: BoardTemplate | None = None

    def set_template(self, template: BoardTemplate) -> None:
        self._template = template

    def open_board(self, board: str) -> None:
        for index, (x, y) in enumerate(self._entries.get(board, [])):
            if index:
                self._sleep(self._tap_settle_seconds)
            self._capture.tap(x, y)

    def advance(self) -> None:
        if self._template is None:
            raise RuntimeError("未设置模板")
        frame = self._capture.screenshot()
        spec = self._template.scroll
        self._capture.swipe(
            int(spec.x * frame.width),
            int(spec.y1 * frame.height),
            int(spec.x * frame.width),
            int(spec.y2 * frame.height),
            spec.duration_ms,
        )
        self._sleep(self._settle_seconds)

    def at_end(self) -> bool:
        if self._template is None:
            raise RuntimeError("未设置模板")
        frame = self._capture.screenshot()
        return self._end_detector.is_end(frame, self._template.end_marker)
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_navigator.py -v`
Expected: PASS（4 passed）

- [ ] **Step 5: 提交**

```bash
git add client/navigator.py tests/test_navigator.py
git commit -m "feat: 板块导航与到底检测接口"
```

---

## Task 13: 采集流水线编排与 CLI

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\collector.py`
- Create: `C:\Users\beni3\claude\shuaitu-intel\client\cli.py`
- Modify: `C:\Users\beni3\claude\shuaitu-intel\client\review.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_collector.py`
- Test: `C:\Users\beni3\claude\shuaitu-intel\tests\test_review.py`

- [ ] **Step 1: 写失败测试 `tests/test_collector.py`**

```python
from client.collector import Collector
from client.models import MatchResult, RawRecord, TextResult, Knowledge
from client.templates import BoardTemplate, EndMarker, ScrollSpec


def _template() -> BoardTemplate:
    return BoardTemplate(
        board="attack", fields={}, icon_regions={},
        end_marker=EndMarker((0, 0, 1, 1), "end.png", 0.9),
        scroll=ScrollSpec(0.5, 0.8, 0.3, 200),
    )


def _raw(defender: str) -> RawRecord:
    return RawRecord(
        board="attack",
        fields={
            "attacker": TextResult("张三", 0.9),
            "defender": TextResult(defender, 0.95),
            "alliance": TextResult("同盟", 0.9),
            "coord": TextResult("(1,2)", 0.9),
            "general_1": TextResult("甲", 0.9),
            "general_2": TextResult("乙", 0.9),
            "general_3": TextResult("丙", 0.9),
            "skill_1": TextResult("战法1", 0.9),
            "skill_2": TextResult("战法2", 0.9),
            "occurred_at": TextResult("2026-12-05", 0.9),
            "result": TextResult("胜", 0.9),
            "casualties": TextResult("100", 0.9),
        },
        icons={
            "troop_1": MatchResult("骑", 0.9),
            "troop_2": MatchResult("步", 0.9),
            "troop_3": MatchResult("弓", 0.9),
        },
        card_image=None,
    )


class FakeNav:
    def __init__(self, ends):
        self.ends = list(ends)
        self.advanced = 0

    def set_template(self, t):
        pass

    def open_board(self, board):
        pass

    def advance(self):
        self.advanced += 1

    def at_end(self):
        return self.ends.pop(0) if self.ends else True


class FakeCards:
    def __init__(self, boxes):
        self.boxes = boxes

    def __call__(self, image):
        return self.boxes


class FakeScorer:
    def score(self, record):
        return 0.95


class FakeQueue:
    def __init__(self):
        self.items = []

    def enqueue(self, r):
        self.items.append(r)


def _build(ends, scorer):
    from tests.fakes import FakeCapture, FakeDictionary
    raw = _raw("李四")
    queue = FakeQueue()
    collector = Collector(
        capture=FakeCapture(),
        navigator=FakeNav(ends),
        cards=FakeCards([(0, 0, 100, 50)]),
        parser=type("P", (), {"parse": lambda self, f, t: raw})(),
        dictionary=FakeDictionary(),
        scorer=scorer,
        queue=queue,
        template=_template(),
        threshold=0.75,
        max_cards=10,
        sleeper=lambda ms: None,
    )
    return collector, queue


def test_collect_stops_at_end_and_returns_records():
    collector, _queue = _build([False, True], FakeScorer())
    records = collector.collect("attack")
    assert len(records) == 2
    assert records[0].defender == "李四"
    assert records[0].low_confidence is False


def test_low_confidence_records_are_enqueued():
    class LowScorer:
        def score(self, record):
            return 0.1

    collector, queue = _build([True], LowScorer())
    collector.collect("attack")
    assert len(queue.items) == 1


def test_parser_receives_cropped_card_frame():
    from tests.fakes import FakeCapture, FakeDictionary

    class RecordingParser:
        def __init__(self):
            self.sizes = []

        def parse(self, frame, template):
            self.sizes.append((frame.width, frame.height))
            return _raw("李四")

    parser = RecordingParser()
    collector = Collector(
        capture=FakeCapture(),
        navigator=FakeNav([True]),
        cards=FakeCards([(10, 20, 100, 50)]),
        parser=parser,
        dictionary=FakeDictionary(),
        scorer=FakeScorer(),
        queue=FakeQueue(),
        template=_template(),
        threshold=0.75,
        max_cards=10,
        sleeper=lambda ms: None,
    )
    collector.collect("attack")
    assert parser.sizes == [(100, 50)]


def test_jitter_is_applied_in_seconds():
    from tests.fakes import FakeCapture, FakeDictionary

    calls = []
    collector = Collector(
        capture=FakeCapture(),
        navigator=FakeNav([True]),
        cards=FakeCards([(0, 0, 100, 50)]),
        parser=type("P", (), {"parse": lambda self, f, t: _raw("李四")})(),
        dictionary=FakeDictionary(),
        scorer=FakeScorer(),
        queue=FakeQueue(),
        template=_template(),
        threshold=0.75,
        max_cards=10,
        sleeper=calls.append,
        jitter_ms=(80, 260),
    )
    collector.collect("attack")
    assert len(calls) == 1
    assert 0.08 <= calls[0] <= 0.26
```

- [ ] **Step 1b: 校对完成信号（修改 `client/review.py` 与 `tests/test_review.py`）**

`MemoryReviewQueue` 增加完成事件，页面增加「完成」按钮；`/finish` 置位事件，CLI 后台运行服务并等待事件或超时。

```python
# review.py 顶部
import threading

# MemoryReviewQueue.__init__ 内
self._finished = threading.Event()

# 新增方法
def finish(self) -> None:
    self._finished.set()

def wait_finished(self, timeout: float | None = None) -> bool:
    return self._finished.wait(timeout)

# _PAGE 末尾追加
<form method="post" action="/finish"><button>完成校对并提交</button></form>

# create_app 内新增路由
@app.post("/finish")
def finish():
    queue.finish()
    return "校对完成，可关闭页面"
```

测试（追加到 `tests/test_review.py`）：

```python
def test_finish_event_set_and_wait():
    queue = MemoryReviewQueue()
    assert queue.wait_finished(0) is False
    queue.finish()
    assert queue.wait_finished(0) is True


def test_finish_route_sets_event():
    from client.review import create_app

    queue = MemoryReviewQueue()
    resp = create_app(queue).test_client().post("/finish")
    assert resp.status_code == 200
    assert queue.wait_finished(0) is True
```

- [ ] **Step 2: 运行确认失败**

Run: `pytest tests/test_collector.py -v`
Expected: FAIL，`ModuleNotFoundError`

- [ ] **Step 3: 写 `client/collector.py`**

```python
from __future__ import annotations

import random
import time
from typing import Callable

from client.interfaces import (
    CaptureSource,
    ConfidenceScorer,
    DictionaryRepository,
    Navigator,
    ReviewQueue,
    TemplateParser,
)
from client.models import Frame, RawRecord, Record
from client.templates import BoardTemplate

_LIST_FIELDS = {
    "generals": ("general_1", "general_2", "general_3"),
    "troop_types": ("troop_1", "troop_2", "troop_3"),
    "skills": ("skill_1", "skill_2"),
}

_TEXT_FIELDS = (
    "attacker", "defender", "alliance", "coord",
    "occurred_at", "result", "casualties",
)


class Collector:
    def __init__(
        self,
        capture: CaptureSource,
        navigator: Navigator,
        cards: Callable,
        parser: TemplateParser,
        dictionary: DictionaryRepository,
        scorer: ConfidenceScorer,
        queue: ReviewQueue,
        template: BoardTemplate,
        threshold: float,
        max_cards: int,
        sleeper: Callable[[float], None] = time.sleep,
        jitter_ms: tuple[int, int] = (80, 260),
    ) -> None:
        self._capture = capture
        self._navigator = navigator
        self._cards = cards
        self._parser = parser
        self._dictionary = dictionary
        self._scorer = scorer
        self._queue = queue
        self._template = template
        self._threshold = threshold
        self._max_cards = max_cards
        self._sleep = sleeper
        self._jitter_ms = jitter_ms

    def _pause(self) -> None:
        self._sleep(random.randint(*self._jitter_ms) / 1000.0)

    def sync_dictionary(self, version: int | None) -> None:
        self._dictionary.sync(version)

    @staticmethod
    def _text(raw: RawRecord, field: str) -> str:
        result = raw.fields.get(field)
        return result.text if result else ""

    def _assemble(self, raw: RawRecord) -> Record:
        text = {field: self._text(raw, field) for field in _TEXT_FIELDS}
        lists = {
            "generals": [
                self._dictionary.correct_general(self._text(raw, source))
                for source in _LIST_FIELDS["generals"]
            ],
            "troop_types": [
                (raw.icons[source].label if raw.icons.get(source) else "")
                for source in _LIST_FIELDS["troop_types"]
            ],
            "skills": [
                self._dictionary.correct_skill(self._text(raw, source))
                for source in _LIST_FIELDS["skills"]
            ],
        }
        return Record(board=raw.board, **text, **lists)

    def collect(self, board: str) -> list[Record]:
        self._navigator.set_template(self._template)
        self._navigator.open_board(board)
        self._pause()
        collected: list[Record] = []
        for _ in range(self._max_cards):
            frame = self._capture.screenshot()
            image_height, image_width = frame.image.shape[:2]
            for x, y, width, height in self._cards(frame.image):
                if len(collected) >= self._max_cards:
                    break
                x = max(0, x)
                y = max(0, y)
                width = min(width, image_width - x)
                height = min(height, image_height - y)
                if width <= 0 or height <= 0:
                    continue
                card = frame.image[y:y + height, x:x + width]
                card_frame = Frame(image=card, width=width, height=height)
                raw = self._parser.parse(card_frame, self._template)
                record = self._assemble(raw)
                record.confidence = self._scorer.score(record)
                record.low_confidence = record.confidence < self._threshold
                if record.low_confidence:
                    self._queue.enqueue(record)
                collected.append(record)
            if len(collected) >= self._max_cards:
                break
            self._navigator.advance()
            if self._navigator.at_end():
                break
            self._pause()
        return collected
```

- [ ] **Step 4: 写 `client/cli.py`**

```python
from __future__ import annotations

import argparse
import logging
import threading
from pathlib import Path

from werkzeug.serving import make_server

from client.adb import AdbCapture
from client.cards import detect_cards
from client.collector import Collector
from client.confidence import FieldConfidenceScorer
from client.config import Config
from client.dictionary import HttpDictionary
from client.icons import OpenCvIconMatcher
from client.navigator import TapNavigator
from client.ocr import PaddleOcrEngine
from client.parsers.attack import AttackParser
from client.review import MemoryReviewQueue, create_app
from client.store import SqliteLocalStore
from client.templates import load_template
from client.upload import HttpUploader, HmacSigner

logger = logging.getLogger("shuaitu")


class NullEndDetector:
    def is_end(self, frame, marker) -> bool:
        return False


def build_collector(config: Config, board: str) -> tuple[Collector, MemoryReviewQueue]:
    template = load_template(config.boards_dir / f"{board}.json")
    capture = AdbCapture(config.adb_serial)
    queue = MemoryReviewQueue()
    parser = AttackParser(template, PaddleOcrEngine(), OpenCvIconMatcher())
    collector = Collector(
        capture=capture,
        navigator=TapNavigator(capture, {}, NullEndDetector()),
        cards=detect_cards,
        parser=parser,
        dictionary=HttpDictionary(config.knowledge_url),
        scorer=FieldConfidenceScorer(),
        queue=queue,
        template=template,
        threshold=config.confidence_threshold,
        max_cards=config.max_cards_per_board,
        jitter_ms=config.jitter_ms,
    )
    return collector, queue


def serve_review(queue: MemoryReviewQueue, port: int, timeout: float) -> None:
    server = make_server("127.0.0.1", port, create_app(queue))
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    queue.wait_finished(timeout)
    server.shutdown()
    worker.join()


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser(prog="shuaitu-collect")
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--board", default="attack")
    args = ap.parse_args(argv)
    config = Config.load(args.config)
    collector, queue = build_collector(config, args.board)
    collector.sync_dictionary(None)
    collected = collector.collect(args.board)
    logger.info("采集完成，%d 条，待校对 %d 条", len(collected), len(queue.pending()))

    try:
        serve_review(queue, config.review_port, config.review_timeout_seconds)
    except KeyboardInterrupt:
        logger.warning("校对被中断，保存当前已采集数据")
    final = queue.merge(collected)
    store = SqliteLocalStore(config.store_path)
    try:
        batch_id = store.save_batch(final)
        logger.info("已入库批次 %s，%d 条", batch_id, len(final))
        if final:
            signer = HmacSigner(config.hmac_secret)
            uploader = HttpUploader(config.upload_url, config.upload_key, signer)
            try:
                uploader.upload(batch_id, final)
                store.mark_uploaded(batch_id)
                logger.info("已上传批次 %s", batch_id)
            finally:
                uploader.close()
    finally:
        store.close()
    return 0
```

- [ ] **Step 5: 运行确认通过**

Run: `.venv\Scripts\python.exe -m pytest tests/test_collector.py tests/test_review.py -v`
Expected: PASS（4 + 7 passed）

- [ ] **Step 6: 提交**

```bash
git add client/collector.py client/cli.py client/review.py tests/test_collector.py tests/test_review.py
git commit -m "feat: 采集流水线编排与命令行入口"
```

**已知限制（集成阶段处理）：**
- 坐标系混用：`fields`/`icon_regions` 按“卡片裁剪图”归一化；`end_marker.region`/`scroll` 按整屏归一化，模板注释需写明。
- 采集结果不去重：同屏多框或跨页重复由 `store` 批内签名兜底（首条胜出），校对页仍可能显示重复。
- `NullEndDetector` 恒 `False`，需真实「到底」图标模板与片段后接入，否则会滚满 `max_cards`。

---

## Task 14: 全量回归、README 与示例配置

**Files:**
- Create: `C:\Users\beni3\claude\shuaitu-intel\README.md`
- Modify: `C:\Users\beni3\claude\shuaitu-intel\config\app.example.yaml`（确认字段齐全）
- Test: 全量 `pytest`

- [ ] **Step 1: 写 `README.md`**

```markdown
# 率土之滨 敌情情报库 · 采集客户端

Windows + MuMu 模拟器（1280×720）采集同盟战报，OCR/图标识别后本地校对并批量上传。

## 安装
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

首次使用 PaddleOCR 会自动下载中文模型；模拟器需开启 ADB 调试。

## 配置
复制 `config/app.example.yaml` 为 `config/app.yaml`，填入上传地址、密钥、HMAC 密钥。

## 校准模板
用真实截图调整 `config/boards/attack.json` 的归一化区域，直至裁切正确：
- `fields` / `icon_regions` 相对**单张卡片裁剪图**归一化；
- `end_marker.region` / `scroll` 相对**整屏截图**归一化（占位值，联调时补真实坐标）。

## 运行
```powershell
shuaitu-collect --config config/app.yaml --board attack
```

整批采集后进入本地校对页（默认 http://127.0.0.1:8765，仅本机）：修改/删除低置信条目，点「完成校对并提交」（或等待 `review_timeout_seconds` 超时）后自动写入 SQLite 并批量上传。

## 已知限制
- 到底检测当前为占位（恒不结束），会滚满 `max_cards_per_board`，需接入真实「到底」图标模板。
- 兵种图标候选模板需在联调时注入，否则兵种标签为空。
- 采集结果不去重；跨批次由服务端按签名去重。

- [ ] **Step 2: 校验示例配置字段齐全**

确认 `config/app.example.yaml` 含：`adb_serial, knowledge_url, upload_url, upload_key, hmac_secret, boards_dir, store_path, review_port, confidence_threshold, review_timeout_seconds, max_cards_per_board, jitter_ms`。

- [ ] **Step 3: 运行全量测试**

Run: `pytest -v`
Expected: 全部 PASS

- [ ] **Step 4: 提交**

```bash
git add README.md config/app.example.yaml
git commit -m "docs: 客户端使用说明与示例配置"
```

---

## 已知待校准项（实现时以真实截图为准，非占位）

- `config/boards/attack.json` 的区域坐标是初值，需按真实截图校准。
- `TapNavigator` 的进入点击坐标（`entries`）在 `cli.build_collector` 目前传空字典，联调时补真实坐标。
- `NullEndDetector` 目前恒返回 False，到底检测将在集成阶段用图标匹配实现。
- 兵种图标候选模板（`BaseParser(icon_candidates=...)`）需在集成阶段从知识库/图标资源目录加载后注入；当前默认空，故生产环境图标标签为空，属已知待接线项。
- `Collector` 只能对武将名用 `correct_general`、对战法用 `correct_skill`；玩家名/同盟/坐标等自由文本**不得**做模糊纠正，避免把不同短名误纠。短名（≤2 字）模糊匹配本质上存在歧义，属已知限制，靠人工校对兜底。
- `FieldConfidenceScorer` 实际是“完整度”而非 OCR 置信度（仅按字段是否填满计分）。集成阶段应把 OCR/图标置信度一并纳入低置信度判定（例如低于 OCR 分数阈值即入校对），当前命名沿用计划。
- 本地存储按批内签名去重；跨批次的相同战报会各成一批，最终由服务端按玩家+阵容签名去重（设计文档 §4.3）。本地库无 schema 迁移机制，改动 `Record` 字段需处理旧数据。
- 本地校对页仅绑定 127.0.0.1、单线程（`threaded=False`），无 CSRF/鉴权；仅作单机自用，不暴露到局域网。
- 上传端暂无重试/退避，且以 HTTP 状态码判断成功；服务端须约定「200 但 ok=false」的错误体，并让客户端按体重试。HMAC 目前只签 body（无时间戳/nonce），仅依赖 HTTPS，重放防护留待后续。
