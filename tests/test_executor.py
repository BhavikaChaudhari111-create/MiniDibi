import pytest

from minidb.catalog import CatalogError
from minidb.disk_btree import DiskBTree
from minidb.executor import ExecutionError, Executor


@pytest.fixture
def db(tmp_path):
    tree = DiskBTree(str(tmp_path / "t.db"), leaf_max=3, internal_max=3)
    ex = Executor(tree)
    ex.execute("CREATE TABLE users (id INT, name TEXT, email TEXT)")
    yield ex
    tree.close()


def fill(db, ids):
    for i in ids:
        db.execute(f"INSERT INTO users VALUES ({i}, 'user{i}', 'user{i}@mail.com')")


def test_create_table_twice_fails(db):
    with pytest.raises(CatalogError):
        db.execute("CREATE TABLE users (id INT, name TEXT, email TEXT)")


def test_unsupported_schema_rejected(tmp_path):
    tree = DiskBTree(str(tmp_path / "x.db"))
    ex = Executor(tree)
    with pytest.raises(CatalogError):
        ex.execute("CREATE TABLE t (a INT, b INT)")
    tree.close()


def test_insert_and_select_all(db):
    fill(db, [3, 1, 2])
    result = db.execute("SELECT * FROM users")
    assert [r[0] for r in result.rows] == [1, 2, 3]
    assert result.message == "(3 rows)"


def test_select_by_id(db):
    fill(db, range(1, 21))
    assert db.execute("SELECT * FROM users WHERE id = 7").rows == [
        (7, "user7", "user7@mail.com")
    ]
    assert db.execute("SELECT * FROM users WHERE id = 99").rows == []


def test_select_id_ranges(db):
    fill(db, range(1, 31))
    ids = lambda sql: [r[0] for r in db.execute(sql).rows]
    assert ids("SELECT * FROM users WHERE id > 27") == [28, 29, 30]
    assert ids("SELECT * FROM users WHERE id >= 27") == [27, 28, 29, 30]
    assert ids("SELECT * FROM users WHERE id < 3") == [1, 2]
    assert ids("SELECT * FROM users WHERE id <= 3") == [1, 2, 3]
    assert ids("SELECT * FROM users WHERE id > 5 AND id < 9") == [6, 7, 8]


def test_select_by_other_column(db):
    fill(db, range(1, 11))
    rows = db.execute("SELECT * FROM users WHERE name = 'user4'").rows
    assert rows == [(4, "user4", "user4@mail.com")]


def test_not_equal_and_combined_conditions(db):
    fill(db, range(1, 11))
    ids = [r[0] for r in db.execute("SELECT * FROM users WHERE id != 5 AND id < 8").rows]
    assert ids == [1, 2, 3, 4, 6, 7]


def test_duplicate_id_rejected(db):
    fill(db, [1])
    with pytest.raises(ExecutionError, match="already exists"):
        db.execute("INSERT INTO users VALUES (1, 'x', 'x@y.com')")


def test_wrong_value_count_rejected(db):
    with pytest.raises(ExecutionError):
        db.execute("INSERT INTO users VALUES (1, 'x')")


def test_wrong_value_types_rejected(db):
    with pytest.raises(ExecutionError):
        db.execute("INSERT INTO users VALUES ('a', 'x', 'y')")
    with pytest.raises(ExecutionError):
        db.execute("INSERT INTO users VALUES (1, 2, 3)")


def test_too_long_text_rejected(db):
    with pytest.raises(ExecutionError):
        db.execute(f"INSERT INTO users VALUES (1, '{'a' * 40}', 'x@y.com')")


def test_unknown_table_and_column(db):
    with pytest.raises(CatalogError):
        db.execute("SELECT * FROM nothing")
    with pytest.raises(CatalogError):
        db.execute("SELECT * FROM users WHERE age = 3")


def test_type_mismatch_in_where(db):
    fill(db, [1])
    with pytest.raises(ExecutionError):
        db.execute("SELECT * FROM users WHERE name = 5")
    with pytest.raises(ExecutionError):
        db.execute("SELECT * FROM users WHERE id = 'a'")


def test_delete_with_where(db):
    fill(db, range(1, 11))
    result = db.execute("DELETE FROM users WHERE id > 7")
    assert result.message == "3 rows deleted."
    assert [r[0] for r in db.execute("SELECT * FROM users").rows] == list(range(1, 8))


def test_delete_all(db):
    fill(db, range(1, 6))
    db.execute("DELETE FROM users")
    assert db.execute("SELECT * FROM users").rows == []


def test_delete_nothing_matches(db):
    fill(db, [1, 2])
    assert db.execute("DELETE FROM users WHERE id = 99").message == "0 rows deleted."


def test_update_with_where(db):
    fill(db, range(1, 6))
    result = db.execute("UPDATE users SET name = 'bob' WHERE id = 3")
    assert result.message == "1 rows updated."
    assert db.execute("SELECT * FROM users WHERE id = 3").rows == [
        (3, "bob", "user3@mail.com")
    ]


def test_update_all_rows(db):
    fill(db, range(1, 5))
    db.execute("UPDATE users SET email = 'same@mail.com'")
    emails = {r[2] for r in db.execute("SELECT * FROM users").rows}
    assert emails == {"same@mail.com"}


def test_update_id_rejected(db):
    fill(db, [1])
    with pytest.raises(ExecutionError):
        db.execute("UPDATE users SET id = 5 WHERE id = 1")


def test_update_too_long_value_changes_nothing(db):
    fill(db, [1, 2])
    with pytest.raises(ExecutionError):
        db.execute(f"UPDATE users SET name = '{'a' * 40}'")
    assert db.execute("SELECT * FROM users WHERE id = 1").rows[0][1] == "user1"