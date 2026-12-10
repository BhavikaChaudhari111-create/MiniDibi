import os

import pytest

from minidb.disk_btree import DiskBTree
from minidb.executor import ExecutionError, Executor
from minidb.pager import PAGE_SIZE, Pager, SimulatedCrash


def page(byte):
    return bytes([byte]) * PAGE_SIZE


def crash(pager):
    """Imitate a power cut: drop the process state without any clean shutdown."""
    pager.dirty.clear()
    pager.file.close()


def committed_old_state(path):
    p = Pager(path)
    p.write_page(0, page(1))
    p.write_page(1, page(1))
    p.commit()
    return p


# ---------- pager level ----------

def test_commit_persists(tmp_path):
    path = str(tmp_path / "a.db")
    p = committed_old_state(path)
    p.close()
    p2 = Pager(path)
    assert p2.num_pages == 2
    assert p2.read_page(1) == page(1)
    p2.close()


def test_rollback_discards_changes(tmp_path):
    p = committed_old_state(str(tmp_path / "a.db"))
    p.write_page(0, page(2))
    p.allocate_page()
    p.rollback()
    assert p.read_page(0) == page(1)
    assert p.num_pages == 2
    p.close()


def test_uncommitted_writes_lost_on_crash(tmp_path):
    path = str(tmp_path / "a.db")
    p = committed_old_state(path)
    p.write_page(0, page(2))
    crash(p)
    p2 = Pager(path)
    assert p2.read_page(0) == page(1)
    p2.close()


@pytest.mark.parametrize("point", ["wal_partial", "after_wal", "mid_apply", "after_apply"])
def test_crash_during_commit_is_all_or_nothing(tmp_path, point):
    path = str(tmp_path / "a.db")
    p = committed_old_state(path)
    p.write_page(0, page(2))
    p.write_page(1, page(2))
    p.write_page(2, page(2))
    p.crash_at = point
    with pytest.raises(SimulatedCrash):
        p.commit()
    crash(p)

    p2 = Pager(path)  # recovery runs here
    pages = [p2.read_page(i) for i in range(p2.num_pages)]
    if point == "wal_partial":
        assert pages == [page(1), page(1)]          # transaction vanished
    else:
        assert pages == [page(2), page(2), page(2)]  # transaction fully applied
    assert not os.path.exists(path + "-wal")
    p2.close()


def test_corrupt_wal_is_ignored(tmp_path):
    path = str(tmp_path / "a.db")
    p = committed_old_state(path)
    p.write_page(0, page(2))
    p.crash_at = "after_wal"
    with pytest.raises(SimulatedCrash):
        p.commit()
    crash(p)

    wal = path + "-wal"
    data = bytearray(open(wal, "rb").read())
    data[100] ^= 0xFF  # flip one byte inside the logged page
    open(wal, "wb").write(bytes(data))

    p2 = Pager(path)
    assert p2.read_page(0) == page(1)
    p2.close()


# ---------- SQL level ----------

@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "t.db")
    tree = DiskBTree(path, leaf_max=3, internal_max=3)
    ex = Executor(tree)
    ex.execute("CREATE TABLE users (id INT, name TEXT, email TEXT)")
    ex.path = path
    yield ex
    tree.close()


def ids(ex):
    return [r[0] for r in ex.execute("SELECT * FROM users").rows]


def test_rollback_undoes_inserts_and_splits(db):
    db.execute("INSERT INTO users VALUES (1, 'a', 'a@m.com')")
    db.execute("BEGIN")
    for i in range(2, 60):
        db.execute(f"INSERT INTO users VALUES ({i}, 'u{i}', 'u{i}@m.com')")
    assert len(ids(db)) == 59
    db.execute("ROLLBACK")
    assert ids(db) == [1]
    db.tree.validate()


def test_commit_keeps_changes(db):
    db.execute("BEGIN")
    db.execute("INSERT INTO users VALUES (1, 'a', 'a@m.com')")
    db.execute("INSERT INTO users VALUES (2, 'b', 'b@m.com')")
    db.execute("COMMIT")
    assert ids(db) == [1, 2]


def test_rollback_undoes_update_and_delete(db):
    db.execute("INSERT INTO users VALUES (1, 'a', 'a@m.com')")
    db.execute("INSERT INTO users VALUES (2, 'b', 'b@m.com')")
    db.execute("BEGIN")
    db.execute("UPDATE users SET name = 'zzz'")
    db.execute("DELETE FROM users WHERE id = 2")
    db.execute("ROLLBACK")
    assert db.execute("SELECT * FROM users").rows == [
        (1, "a", "a@m.com"), (2, "b", "b@m.com")
    ]


def test_failed_statement_changes_nothing(db):
    db.execute("INSERT INTO users VALUES (1, 'a', 'a@m.com')")
    with pytest.raises(ExecutionError):
        db.execute("INSERT INTO users VALUES (1, 'dup', 'd@m.com')")
    assert ids(db) == [1]


def test_commit_and_rollback_need_a_transaction(db):
    with pytest.raises(ExecutionError):
        db.execute("COMMIT")
    with pytest.raises(ExecutionError):
        db.execute("ROLLBACK")
    db.execute("BEGIN")
    with pytest.raises(ExecutionError):
        db.execute("BEGIN")


def test_uncommitted_transaction_lost_after_crash(db):
    db.execute("INSERT INTO users VALUES (1, 'a', 'a@m.com')")
    db.execute("BEGIN")
    db.execute("INSERT INTO users VALUES (2, 'b', 'b@m.com')")
    crash(db.tree.pager)

    tree2 = DiskBTree(db.path, leaf_max=3, internal_max=3)
    ex2 = Executor(tree2)
    assert ids(ex2) == [1]
    tree2.validate()
    tree2.close()