import pytest

from minidb.disk_btree import DiskBTree
from minidb.executor import Executor
from minidb.repl import run_sql


@pytest.fixture
def ex(tmp_path):
    tree = DiskBTree(str(tmp_path / "t.db"))
    yield Executor(tree)
    tree.close()


def test_full_session(ex):
    assert "created" in run_sql(ex, "CREATE TABLE users (id INT, name TEXT, email TEXT);")
    assert "inserted" in run_sql(ex, "INSERT INTO users VALUES (2, 'bob', 'bob@mail.com');")
    out = run_sql(ex, "SELECT * FROM users;")
    assert "bob@mail.com" in out
    assert "(1 rows)" in out


def test_errors_become_text_not_crashes(ex):
    run_sql(ex, "CREATE TABLE users (id INT, name TEXT, email TEXT);")
    assert run_sql(ex, "SELEKT * FROM users;").startswith("Error")
    assert run_sql(ex, "SELECT * FROM nothing;").startswith("Error")
    assert run_sql(ex, "SELECT * FROM users WHERE name = 'oops;").startswith("Error")
    assert run_sql(ex, "INSERT INTO users VALUES (1, 'a');").startswith("Error")


def test_second_table_rejected(ex):
    run_sql(ex, "CREATE TABLE users (id INT, name TEXT, email TEXT);")
    out = run_sql(ex, "CREATE TABLE other (id INT, name TEXT, email TEXT);")
    assert out.startswith("Error")


def test_table_survives_restart(tmp_path):
    path = str(tmp_path / "r.db")
    tree = DiskBTree(path)
    ex = Executor(tree)
    run_sql(ex, "CREATE TABLE users (id INT, name TEXT, email TEXT);")
    run_sql(ex, "INSERT INTO users VALUES (1, 'ravi', 'ravi@mail.com');")
    tree.close()

    tree2 = DiskBTree(path)
    ex2 = Executor(tree2)  # no CREATE TABLE needed this time
    assert "ravi@mail.com" in run_sql(ex2, "SELECT * FROM users WHERE id = 1;")
    tree2.close()