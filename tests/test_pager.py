import pytest
from minidb.pager import Pager, PAGE_SIZE


def test_new_file_has_zero_pages(tmp_path):
    pager = Pager(str(tmp_path / "test.db"))
    assert pager.num_pages == 0
    pager.close()


def test_write_and_read_page(tmp_path):
    pager = Pager(str(tmp_path / "test.db"))
    data = b"hello" + bytes(PAGE_SIZE - 5)
    pager.write_page(0, data)
    assert pager.read_page(0) == data
    pager.close()


def test_data_survives_reopen(tmp_path):
    path = str(tmp_path / "test.db")
    pager = Pager(path)
    data = b"persist me" + bytes(PAGE_SIZE - 10)
    pager.write_page(0, data)
    pager.close()

    pager2 = Pager(path)
    assert pager2.num_pages == 1
    assert pager2.read_page(0) == data
    pager2.close()


def test_allocate_page(tmp_path):
    pager = Pager(str(tmp_path / "test.db"))
    assert pager.allocate_page() == 0
    assert pager.allocate_page() == 1
    assert pager.num_pages == 2
    pager.close()


def test_wrong_size_rejected(tmp_path):
    pager = Pager(str(tmp_path / "test.db"))
    with pytest.raises(ValueError):
        pager.write_page(0, b"too short")
    pager.close()


def test_read_missing_page_fails(tmp_path):
    pager = Pager(str(tmp_path / "test.db"))
    with pytest.raises(IndexError):
        pager.read_page(5)
    pager.close()