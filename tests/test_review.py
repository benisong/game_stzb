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
