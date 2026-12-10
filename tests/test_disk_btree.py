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

def test_delete_existing_and_missing(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(1, 21):
        tree.insert(k, f"u{k}", "x@y.com")
    assert tree.delete(7) is True
    assert tree.delete(7) is False
    assert tree.delete(999) is False
    assert tree.search(7) is None
    assert tree.num_rows == 19
    tree.validate()
    tree.close()


def test_delete_everything_then_reinsert(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(1, 51):
        tree.insert(k, f"u{k}", "x@y.com")
    for k in range(1, 51):
        assert tree.delete(k) is True
    assert tree.num_rows == 0
    assert list(tree.scan()) == []
    for k in range(50, 0, -1):
        tree.insert(k, f"n{k}", "x@y.com")
    tree.validate()
    assert [k for k, _ in tree.scan()] == list(range(1, 51))
    tree.close()


def test_random_insert_delete_matches_dict(tmp_path):
    rng = random.Random(3)
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    expected = {}
    for _ in range(2000):
        k = rng.randrange(300)
        if rng.random() < 0.6:
            if k not in expected:
                tree.insert(k, f"u{k}", "x@y.com")
                expected[k] = f"u{k}"
        else:
            assert tree.delete(k) == (k in expected)
            expected.pop(k, None)
    tree.validate()
    assert [k for k, _ in tree.scan()] == sorted(expected)
    for k, name in expected.items():
        assert tree.search(k)[1] == name
    tree.close()


def test_range_scan_skips_deleted_rows(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(1, 31):
        tree.insert(k, f"u{k}", "x@y.com")
    for k in range(10, 21):
        tree.delete(k)
    assert [k for k, _ in tree.scan(5, 25)] == [5, 6, 7, 8, 9, 21, 22, 23, 24, 25]
    tree.close()


def test_update_row(tmp_path):
    tree = make(tmp_path, leaf_max=3, internal_max=3)
    for k in range(1, 11):
        tree.insert(k, f"u{k}", "x@y.com")
    assert tree.update(4, "changed", "new@mail.com") is True
    assert tree.search(4) == (4, "changed", "new@mail.com")
    assert tree.update(99, "a", "b") is False
    assert tree.num_rows == 10
    tree.validate()
    tree.close()


def test_delete_survives_restart(tmp_path):
    path = str(tmp_path / "t.db")
    tree = DiskBTree(path, leaf_max=3, internal_max=3)
    for k in range(1, 21):
        tree.insert(k, f"u{k}", "x@y.com")
    tree.delete(5)
    tree.update(6, "six", "six@mail.com")
    tree.close()

    tree2 = DiskBTree(path, leaf_max=3, internal_max=3)
    assert tree2.num_rows == 19
    assert tree2.search(5) is None
    assert tree2.search(6) == (6, "six", "six@mail.com")
    tree2.validate()
    tree2.close()
            