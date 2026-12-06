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
            raise ValueError("配置根节点必须是映射")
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
            return p if p.is_absolute() else (base / p).resolve()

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
