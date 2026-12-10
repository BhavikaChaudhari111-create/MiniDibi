import struct
from bisect import bisect_left, bisect_right

from minidb.btree import DuplicateKeyError
from minidb.node import (
    INTERNAL_MAX_KEYS,
    LEAF_MAX_KEYS,
    NO_PAGE,
    InternalPage,
    LeafPage,
    parse_page,
)
from minidb.pager import PAGE_SIZE, Pager
from minidb.row import deserialize_row, serialize_row

MAGIC = b"MDB1"
HEADER_FORMAT = "<4sII32s"  # magic, root page, row count, table name


class DiskBTree:
    def __init__(self, filename, leaf_max=LEAF_MAX_KEYS, internal_max=INTERNAL_MAX_KEYS):
        if not 2 <= leaf_max <= LEAF_MAX_KEYS:
            raise ValueError(f"leaf_max must be between 2 and {LEAF_MAX_KEYS}")
        if not 3 <= internal_max <= INTERNAL_MAX_KEYS:
            raise ValueError(f"internal_max must be between 3 and {INTERNAL_MAX_KEYS}")
        self.leaf_max = leaf_max
        self.internal_max = internal_max
        self.pager = Pager(filename)

        if self.pager.num_pages == 0:
            # Brand new database: header page + an empty root leaf
            self.pager.allocate_page()
            self.root = self.pager.allocate_page()
            self.num_rows = 0
            self.table_name = ""
            self._write(self.root, LeafPage())
            self._save_header()
            self.pager.commit()
        else:
            magic, self.root, self.num_rows, raw_name = struct.unpack_from(
                HEADER_FORMAT, self.pager.read_page(0), 0
            )
            if magic != MAGIC:
                raise ValueError("not a MiniDibi database file")
            self.table_name = raw_name.rstrip(b"\x00").decode("utf-8")

    # ---------- page helpers ----------

    def _read(self, page_num):
        return parse_page(self.pager.read_page(page_num))

    def _write(self, page_num, node):
        self.pager.write_page(page_num, node.to_bytes())

    def _save_header(self):
        header = struct.pack(
            HEADER_FORMAT,
            MAGIC,
            self.root,
            self.num_rows,
            self.table_name.encode("utf-8"),
        )
        self.pager.write_page(0, header + bytes(PAGE_SIZE - len(header)))

    def set_table_name(self, name):
        if len(name.encode("utf-8")) > 32:
            raise ValueError("table name too long (max 32 bytes)")
        self.table_name = name
        self._save_header()

    # ---------- transactions ----------

    def commit(self):
        self.pager.commit()

    def rollback(self):
        """Discard uncommitted changes and reload the tree state from page 0."""
        self.pager.rollback()
        _, self.root, self.num_rows, raw_name = struct.unpack_from(
            HEADER_FORMAT, self.pager.read_page(0), 0
        )
        self.table_name = raw_name.rstrip(b"\x00").decode("utf-8")

    # ---------- search ----------

    def _find_leaf(self, key):
        page_num = self.root
        node = self._read(page_num)
        while isinstance(node, InternalPage):
            page_num = node.children[bisect_right(node.keys, key)]
            node = self._read(page_num)
        return page_num, node

    def search(self, key):
        _, leaf = self._find_leaf(key)
        i = bisect_left(leaf.keys, key)
        if i < len(leaf.keys) and leaf.keys[i] == key:
            return deserialize_row(leaf.values[i])
        return None

    # ---------- delete and update ----------

    def delete(self, key):
        """Remove a row. Returns True if it existed. Nodes are not rebalanced."""
        page_num, leaf = self._find_leaf(key)
        i = bisect_left(leaf.keys, key)
        if i >= len(leaf.keys) or leaf.keys[i] != key:
            return False
        del leaf.keys[i]
        del leaf.values[i]
        self._write(page_num, leaf)
        self.num_rows -= 1
        self._save_header()
        return True

    def update(self, key, username, email):
        """Overwrite the row with this key. Returns True if it existed."""
        value = serialize_row(key, username, email)  # validate first
        page_num, leaf = self._find_leaf(key)
        i = bisect_left(leaf.keys, key)
        if i >= len(leaf.keys) or leaf.keys[i] != key:
            return False
        leaf.values[i] = value
        self._write(page_num, leaf)
        return True

    # ---------- insert ----------

    def insert(self, key, username, email):
        value = serialize_row(key, username, email)  # validate before changing anything
        result = self._insert(self.root, key, value)
        if result is not None:
            # The root split: create a new root, the tree grows one level
            separator, right_page = result
            new_root = InternalPage([separator], [self.root, right_page])
            new_root_page = self.pager.allocate_page()
            self._write(new_root_page, new_root)
            self.root = new_root_page
        self.num_rows += 1
        self._save_header()

    def _insert(self, page_num, key, value):
        """Returns None, or (separator, new_right_page) if this node split."""
        node = self._read(page_num)

        if isinstance(node, LeafPage):
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                raise DuplicateKeyError(f"Key {key} already exists")
            node.keys.insert(i, key)
            node.values.insert(i, value)
            if len(node.keys) > self.leaf_max:
                return self._split_leaf(page_num, node)
            self._write(page_num, node)
            return None

        i = bisect_right(node.keys, key)
        result = self._insert(node.children[i], key, value)
        if result is None:
            return None

        separator, right_page = result
        node.keys.insert(i, separator)
        node.children.insert(i + 1, right_page)
        if len(node.keys) > self.internal_max:
            return self._split_internal(page_num, node)
        self._write(page_num, node)
        return None

    def _split_leaf(self, page_num, node):
        mid = len(node.keys) // 2
        right = LeafPage(node.keys[mid:], node.values[mid:], node.next_leaf)
        right_page = self.pager.allocate_page()
        node.keys = node.keys[:mid]
        node.values = node.values[:mid]
        node.next_leaf = right_page
        self._write(right_page, right)
        self._write(page_num, node)
        return right.keys[0], right_page  # separator is copied up

    def _split_internal(self, page_num, node):
        mid = len(node.keys) // 2
        separator = node.keys[mid]
        right = InternalPage(node.keys[mid + 1 :], node.children[mid + 1 :])
        right_page = self.pager.allocate_page()
        node.keys = node.keys[:mid]
        node.children = node.children[: mid + 1]
        self._write(right_page, right)
        self._write(page_num, node)
        return separator, right_page  # separator is moved up

    # ---------- scan ----------

    def scan(self, start=None, end=None):
        """Yield (key, row) in sorted order. start and end are inclusive."""
        if start is None:
            node = self._read(self.root)
            while isinstance(node, InternalPage):
                node = self._read(node.children[0])
        else:
            _, node = self._find_leaf(start)

        while True:
            for key, value in zip(node.keys, node.values):
                if start is not None and key < start:
                    continue
                if end is not None and key > end:
                    return
                yield key, deserialize_row(value)
            if node.next_leaf == NO_PAGE:
                return
            node = self._read(node.next_leaf)

    # ---------- helpers ----------

    def height(self):
        h = 1
        node = self._read(self.root)
        while isinstance(node, InternalPage):
            node = self._read(node.children[0])
            h += 1
        return h

    def validate(self):
        """Raise AssertionError if any B-tree rule is broken."""
        leaf_depths = set()

        def check(page_num, low, high, depth):
            node = self._read(page_num)
            assert node.keys == sorted(node.keys), "keys not sorted"
            for k in node.keys:
                if low is not None:
                    assert k >= low, "key below allowed range"
                if high is not None:
                    assert k < high, "key above allowed range"
            if isinstance(node, LeafPage):
                assert len(node.keys) <= self.leaf_max, "leaf too full"
                leaf_depths.add(depth)
                return
            assert len(node.keys) <= self.internal_max, "internal too full"
            assert len(node.children) == len(node.keys) + 1, "bad child count"
            bounds = [low] + node.keys + [high]
            for i, child in enumerate(node.children):
                check(child, bounds[i], bounds[i + 1], depth + 1)

        check(self.root, None, None, 0)
        assert len(leaf_depths) == 1, "leaves are at different depths"
        assert sum(1 for _ in self.scan()) == self.num_rows, "row count mismatch"

    def close(self):
        self._save_header()
        self.pager.close()