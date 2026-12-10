import random

import pytest

from minidb.btree import DuplicateKeyError
from minidb.disk_btree import DiskBTree


def make(tmp_path, **kwargs):
    return DiskBTree(str(tmp_path / "t.db"), **kwargs)


def test_empty_tree(tmp_path):
    tree = make(tmp_path)
    assert tree.search(1) is None
    assert list(tree.scan()) == []
    assert tree.num_rows == 0
    tree.close()


def test_insert_and_search(tmp_path):
    tree = make(tmp_path)
    tree.insert(5, "five", "five@mail.com")
    tree.insert(2, "two", "two@mail.com")
    assert tree.search(5) == (5, "five", "five@mail.com")
    assert tree.search(2) == (2, "two", "two@mail.com")
    assert tree.search(9) is None
    tree.close()


def test_duplicate_key_rejected(tmp_path):
    tree = make(tmp_path)
    tree.insert(1, "a", "a@mail.com")
    with pytest.raises(DuplicateKeyError):
        tree.insert(1, "b", "b@mail.com")
    assert tree.num_rows == 1
    assert tree.search(1) == (1, "a", "a@mail.com")
    tree.close()


def test_invalid_row_changes_nothing(tmp_path):
    tree = make(tmp_path)
    with pytest.raises(ValueError):
        tree.insert(1, "a" * 33, "x@y.com")
    assert tree.num_rows == 0
    tree.close()


def test_sequential_inserts_with_tiny_nodes(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(1, 101):
        tree.insert(k, f"u{k}", f"u{k}@mail.com")
    tree.validate()
    assert tree.height() >= 3
    assert all(tree.search(k)[0] == k for k in range(1, 101))
    tree.close()


def test_reverse_inserts_with_tiny_nodes(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(100, 0, -1):
        tree.insert(k, f"u{k}", f"u{k}@mail.com")
    tree.validate()
    assert [k for k, _ in tree.scan()] == list(range(1, 101))
    tree.close()


@pytest.mark.parametrize("leaf_max,internal_max", [(2, 3), (3, 3), (4, 5), (13, 511)])
def test_random_inserts_match_dict(tmp_path, leaf_max, internal_max):
    rng = random.Random(7)
    keys = rng.sample(range(100000), 1500)
    tree = make(tmp_path, leaf_max=leaf_max, internal_max=internal_max)
    for k in keys:
        tree.insert(k, f"u{k}", f"u{k}@mail.com")
    tree.validate()
    for k in keys:
        assert tree.search(k) == (k, f"u{k}", f"u{k}@mail.com")
    assert [k for k, _ in tree.scan()] == sorted(keys)
    tree.close()


def test_range_scan(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(1, 51):
        tree.insert(k, f"u{k}", "x@y.com")
    assert [k for k, _ in tree.scan(10, 15)] == [10, 11, 12, 13, 14, 15]
    assert [k for k, _ in tree.scan(48)] == [48, 49, 50]
    assert [k for k, _ in tree.scan(end=3)] == [1, 2, 3]
    tree.close()


def test_data_survives_restart(tmp_path):
    path = str(tmp_path / "t.db")
    rng = random.Random(1)
    keys = rng.sample(range(10000), 300)

    tree = DiskBTree(path, leaf_max=3, internal_max=3)
    for k in keys:
        tree.insert(k, f"u{k}", f"u{k}@mail.com")
    tree.close()

    tree2 = DiskBTree(path, leaf_max=3, internal_max=3)
    assert tree2.num_rows == 300
    tree2.validate()
    for k in keys:
        assert tree2.search(k) == (k, f"u{k}", f"u{k}@mail.com")
    tree2.close()


def test_can_keep_inserting_after_restart(tmp_path):
    path = str(tmp_path / "t.db")
    tree = DiskBTree(path, leaf_max=3, internal_max=3)
    for k in range(0, 50, 2):
        tree.insert(k, f"u{k}", "x@y.com")
    tree.close()

    tree2 = DiskBTree(path, leaf_max=3, internal_max=3)
    for k in range(1, 50, 2):
        tree2.insert(k, f"u{k}", "x@y.com")
    tree2.validate()
    assert [k for k, _ in tree2.scan()] == list(range(50))
    tree2.close()


def test_wrong_file_rejected(tmp_path):
    path = tmp_path / "bad.db"
    path.write_bytes(b"X" * 4096)
    with pytest.raises(ValueError):
        DiskBTree(str(path))


def test_bad_limits_rejected(tmp_path):
    with pytest.raises(ValueError):
        make(tmp_path, leaf_max=1)
    with pytest.raises(ValueError):
        make(tmp_path, leaf_max=14)