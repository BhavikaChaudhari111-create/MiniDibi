import random

import pytest

from minidb.btree import BTree, DuplicateKeyError


def test_empty_tree_search_returns_none():
    assert BTree().search(1) is None


def test_insert_and_search():
    tree = BTree()
    tree.insert(5, "five")
    tree.insert(2, "two")
    assert tree.search(5) == "five"
    assert tree.search(2) == "two"
    assert tree.search(9) is None


def test_duplicate_key_rejected():
    tree = BTree()
    tree.insert(1, "a")
    with pytest.raises(DuplicateKeyError):
        tree.insert(1, "b")


def test_duplicate_leaves_tree_unchanged():
    tree = BTree(max_keys=3)
    for k in range(20):
        tree.insert(k, k)
    before = tree.dump()
    with pytest.raises(DuplicateKeyError):
        tree.insert(7, "again")
    assert tree.dump() == before
    assert tree.search(7) == 7


def test_sequential_inserts():
    tree = BTree(max_keys=4)
    for k in range(1, 101):
        tree.insert(k, k * 10)
    tree.validate()
    assert all(tree.search(k) == k * 10 for k in range(1, 101))


def test_reverse_inserts():
    tree = BTree(max_keys=4)
    for k in range(100, 0, -1):
        tree.insert(k, k * 10)
    tree.validate()
    assert [k for k, _ in tree.scan()] == list(range(1, 101))


@pytest.mark.parametrize("max_keys", [3, 4, 5, 8])
def test_random_inserts_match_dict(max_keys):
    rng = random.Random(42)
    keys = rng.sample(range(10000), 2000)
    tree = BTree(max_keys)
    expected = {}
    for k in keys:
        tree.insert(k, f"v{k}")
        expected[k] = f"v{k}"
    tree.validate()
    for k, v in expected.items():
        assert tree.search(k) == v
    assert tree.search(-1) is None
    assert [k for k, _ in tree.scan()] == sorted(expected)


def test_scan_returns_sorted_order():
    tree = BTree(max_keys=3)
    for k in [9, 3, 7, 1, 8, 2, 6, 4, 5]:
        tree.insert(k, str(k))
    assert [k for k, _ in tree.scan()] == [1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_range_scan():
    tree = BTree(max_keys=3)
    for k in range(1, 51):
        tree.insert(k, k)
    assert [k for k, _ in tree.scan(10, 15)] == [10, 11, 12, 13, 14, 15]
    assert [k for k, _ in tree.scan(48)] == [48, 49, 50]
    assert [k for k, _ in tree.scan(end=3)] == [1, 2, 3]


def test_height_grows_slowly():
    tree = BTree(max_keys=4)
    assert tree.height() == 1
    for k in range(1000):
        tree.insert(k, k)
    assert 2 <= tree.height() <= 8


def test_max_keys_too_small_rejected():
    with pytest.raises(ValueError):
        BTree(max_keys=2)