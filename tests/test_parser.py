import pytest

from minidb.parser import (
    Begin, Commit, Condition, CreateTable, Delete, Insert,
    ParseError, Rollback, Select, Update, parse,
)
from minidb.tokenizer import TokenizeError


def test_create_table():
    assert parse("CREATE TABLE users (id INT, name TEXT, email TEXT)") == CreateTable(
        "users", [("id", "INT"), ("name", "TEXT"), ("email", "TEXT")]
    )


def test_insert():
    assert parse("INSERT INTO users VALUES (1, 'ravi', 'ravi@mail.com');") == Insert(
        "users", [1, "ravi", "ravi@mail.com"]
    )


def test_select_all():
    assert parse("SELECT * FROM users") == Select("users", [])


def test_select_with_where():
    assert parse("SELECT * FROM users WHERE id = 5;") == Select(
        "users", [Condition("id", "=", 5)]
    )


def test_select_with_and():
    stmt = parse("select * from users where id >= 3 and name = 'eve'")
    assert stmt == Select("users", [Condition("id", ">=", 3), Condition("name", "=", "eve")])


def test_not_equal_forms_are_the_same():
    assert parse("SELECT * FROM t WHERE a <> 1") == parse("SELECT * FROM t WHERE a != 1")


def test_update():
    assert parse("UPDATE users SET name = 'bob', email = 'b@m.com' WHERE id = 2") == Update(
        "users", [("name", "bob"), ("email", "b@m.com")], [Condition("id", "=", 2)]
    )


def test_update_without_where():
    assert parse("UPDATE users SET name = 'x'") == Update("users", [("name", "x")], [])


def test_delete():
    assert parse("DELETE FROM users WHERE id = 9") == Delete("users", [Condition("id", "=", 9)])


def test_delete_all():
    assert parse("DELETE FROM users") == Delete("users", [])


def test_transaction_statements():
    assert parse("BEGIN") == Begin()
    assert parse("commit;") == Commit()
    assert parse("ROLLBACK") == Rollback()


@pytest.mark.parametrize("bad", [
    "",
    "SELECT",
    "SELECT * users",
    "SELECT * FROM",
    "SELECT * FROM users WHERE",
    "SELECT * FROM users WHERE id",
    "SELECT * FROM users WHERE id =",
    "INSERT INTO users VALUES 1, 2",
    "INSERT INTO users VALUES (1, 2",
    "INSERT INTO users VALUES ()",
    "CREATE TABLE users (id FLOAT)",
    "CREATE TABLE users ()",
    "UPDATE users WHERE id = 1",
    "DELETE users",
    "users",
    "SELECT * FROM users extra",
    "BEGIN COMMIT",
])
def test_bad_statements_rejected(bad):
    with pytest.raises(ParseError):
        parse(bad)


def test_tokenizer_errors_pass_through():
    with pytest.raises(TokenizeError):
        parse("SELECT * FROM users WHERE name = 'oops")


def test_error_message_is_helpful():
    with pytest.raises(ParseError, match="Expected FROM"):
        parse("SELECT * users")