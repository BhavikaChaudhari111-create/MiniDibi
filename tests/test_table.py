import pytest
from minidb.table import Table, ROWS_PER_PAGE


def test_new_table_is_empty(tmp_path):
    table = Table(str(tmp_path / "t.db"))
    assert table.num_rows == 0
    assert table.select_all() == []
    table.close()


def test_insert_and_select(tmp_path):
    table = Table(str(tmp_path / "t.db"))
    table.insert(1, "ravi", "ravi@mail.com")
    table.insert(2, "sita", "sita@mail.com")
    assert table.select_all() == [
        (1, "ravi", "ravi@mail.com"),
        (2, "sita", "sita@mail.com"),
    ]
    table.close()


def test_data_survives_restart(tmp_path):
    path = str(tmp_path / "t.db")
    table = Table(path)
    table.insert(1, "ravi", "ravi@mail.com")
    table.insert(2, "sita", "sita@mail.com")
    table.close()

    table2 = Table(path)
    assert table2.num_rows == 2
    assert table2.get_row(1) == (2, "sita", "sita@mail.com")
    table2.close()


def test_rows_spanning_many_pages(tmp_path):
    path = str(tmp_path / "t.db")
    count = ROWS_PER_PAGE * 3 + 5
    table = Table(path)
    for i in range(count):
        table.insert(i, f"user{i}", f"user{i}@mail.com")
    table.close()

    table2 = Table(path)
    assert table2.num_rows == count
    assert table2.get_row(count - 1) == (count - 1, f"user{count - 1}", f"user{count - 1}@mail.com")
    table2.close()


def test_invalid_insert_changes_nothing(tmp_path):
    table = Table(str(tmp_path / "t.db"))
    with pytest.raises(ValueError):
        table.insert(1, "a" * 33, "x@y.com")
    assert table.num_rows == 0
    table.close()