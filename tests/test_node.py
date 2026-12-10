import pytest

from minidb.node import (
    INTERNAL_MAX_KEYS,
    LEAF_MAX_KEYS,
    InternalPage,
    LeafPage,
    parse_page,
)
from minidb.pager import PAGE_SIZE, Pager
from minidb.row import serialize_row


def make_value(i):
    return serialize_row(i, f"user{i}", f"user{i}@mail.com")


def test_capacity_constants():
    assert LEAF_MAX_KEYS == 13
    assert INTERNAL_MAX_KEYS == 511


def test_leaf_round_trip():
    leaf = LeafPage([1, 5, 9], [make_value(1), make_value(5), make_value(9)], next_leaf=7)
    data = leaf.to_bytes()
    assert len(data) == PAGE_SIZE
    assert parse_page(data) == leaf


def test_empty_leaf_round_trip():
    leaf = LeafPage()
    assert parse_page(leaf.to_bytes()) == leaf


def test_full_leaf_fits_in_page():
    keys = list(range(LEAF_MAX_KEYS))
    leaf = LeafPage(keys, [make_value(k) for k in keys], next_leaf=3)
    assert parse_page(leaf.to_bytes()) == leaf


def test_overfull_leaf_rejected():
    keys = list(range(LEAF_MAX_KEYS + 1))
    leaf = LeafPage(keys, [make_value(k) for k in keys])
    with pytest.raises(ValueError):
        leaf.to_bytes()


def test_wrong_value_size_rejected():
    leaf = LeafPage([1], [b"too short"])
    with pytest.raises(ValueError):
        leaf.to_bytes()


def test_internal_round_trip():
    node = InternalPage(keys=[10, 20], children=[4, 5, 6])
    data = node.to_bytes()
    assert len(data) == PAGE_SIZE
    assert parse_page(data) == node


def test_full_internal_fits_in_page():
    keys = list(range(1, INTERNAL_MAX_KEYS + 1))
    children = list(range(1, INTERNAL_MAX_KEYS + 2))
    node = InternalPage(keys, children)
    assert parse_page(node.to_bytes()) == node


def test_overfull_internal_rejected():
    keys = list(range(INTERNAL_MAX_KEYS + 1))
    children = list(range(1, INTERNAL_MAX_KEYS + 3))
    with pytest.raises(ValueError):
        InternalPage(keys, children).to_bytes()


def test_internal_child_count_must_match():
    with pytest.raises(ValueError):
        InternalPage(keys=[10, 20], children=[4, 5]).to_bytes()


def test_unknown_page_type_rejected():
    with pytest.raises(ValueError):
        parse_page(bytes(PAGE_SIZE))  # first byte 0 is not a valid type
    with pytest.raises(ValueError):
        parse_page(bytes([9]) + bytes(PAGE_SIZE - 1))


def test_node_survives_pager_round_trip(tmp_path):
    path = str(tmp_path / "n.db")
    leaf = LeafPage([2, 4], [make_value(2), make_value(4)], next_leaf=0)
    internal = InternalPage([4], [1, 2])

    pager = Pager(path)
    p1 = pager.allocate_page()
    p2 = pager.allocate_page()
    pager.write_page(p1, leaf.to_bytes())
    pager.write_page(p2, internal.to_bytes())
    pager.close()

    pager2 = Pager(path)
    assert parse_page(pager2.read_page(p1)) == leaf
    assert parse_page(pager2.read_page(p2)) == internal
    pager2.close()