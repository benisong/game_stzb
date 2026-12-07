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
