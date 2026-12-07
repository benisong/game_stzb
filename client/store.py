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