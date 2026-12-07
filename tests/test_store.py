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