from __future__ import annotations

import threading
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
<form method="post" action="/finish"><button>完成校对并提交</button></form>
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
        self._finished = threading.Event()

    def finish(self) -> None:
        self._finished.set()

    def wait_finished(self, timeout: float | None = None) -> bool:
        return self._finished.wait(timeout)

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

    @app.post("/finish")
    def finish():
        queue.finish()
        return "校对完成，可关闭页面"

    return app
