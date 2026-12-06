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
    return (float(value[0]), float(value[1]), float(value[2]), float(value[3]))


def load_template(path: Path) -> BoardTemplate:
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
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
    except KeyError as exc:
        raise TemplateError(f"模板缺少字段: {exc}") from exc
