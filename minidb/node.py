import struct
from dataclasses import dataclass, field

from minidb.pager import PAGE_SIZE
from minidb.row import ROW_SIZE

LEAF = 1
INTERNAL = 2
NO_PAGE = 0  # page 0 is the database header, so 0 can mean "no page"

KEY_FORMAT = "<I"
KEY_SIZE = struct.calcsize(KEY_FORMAT)  # 4

LEAF_HEADER = "<BHI"  # type, num_keys, next_leaf
LEAF_HEADER_SIZE = struct.calcsize(LEAF_HEADER)  # 7
LEAF_CELL_SIZE = KEY_SIZE + ROW_SIZE  # 295
LEAF_MAX_KEYS = (PAGE_SIZE - LEAF_HEADER_SIZE) // LEAF_CELL_SIZE  # 13

INTERNAL_HEADER = "<BH"  # type, num_keys
INTERNAL_HEADER_SIZE = struct.calcsize(INTERNAL_HEADER)  # 3
# n keys need n+1 children, each 4 bytes: 3 + 4*(n+1) + 4*n <= 4096
INTERNAL_MAX_KEYS = (PAGE_SIZE - INTERNAL_HEADER_SIZE - 4) // 8  # 511


@dataclass
class LeafPage:
    keys: list = field(default_factory=list)
    values: list = field(default_factory=list)  # each value is ROW_SIZE bytes
    next_leaf: int = NO_PAGE

    def to_bytes(self):
        if len(self.keys) != len(self.values):
            raise ValueError("keys and values must have the same length")
        if len(self.keys) > LEAF_MAX_KEYS:
            raise ValueError(f"leaf holds at most {LEAF_MAX_KEYS} keys")

        parts = [struct.pack(LEAF_HEADER, LEAF, len(self.keys), self.next_leaf)]
        for key, value in zip(self.keys, self.values):
            if len(value) != ROW_SIZE:
                raise ValueError(f"value must be exactly {ROW_SIZE} bytes")
            parts.append(struct.pack(KEY_FORMAT, key))
            parts.append(value)

        data = b"".join(parts)
        return data + bytes(PAGE_SIZE - len(data))  # pad to a full page


@dataclass
class InternalPage:
    keys: list = field(default_factory=list)
    children: list = field(default_factory=list)  # page numbers

    def to_bytes(self):
        n = len(self.keys)
        if len(self.children) != n + 1:
            raise ValueError("an internal node needs exactly len(keys)+1 children")
        if n > INTERNAL_MAX_KEYS:
            raise ValueError(f"internal node holds at most {INTERNAL_MAX_KEYS} keys")

        data = struct.pack(INTERNAL_HEADER, INTERNAL, n)
        data += struct.pack(f"<{n + 1}I", *self.children)
        data += struct.pack(f"<{n}I", *self.keys)
        return data + bytes(PAGE_SIZE - len(data))


def parse_page(data):
    """Turn 4096 bytes back into a LeafPage or InternalPage."""
    if len(data) != PAGE_SIZE:
        raise ValueError(f"page must be exactly {PAGE_SIZE} bytes")

    node_type = data[0]

    if node_type == LEAF:
        _, n, next_leaf = struct.unpack_from(LEAF_HEADER, data, 0)
        if n > LEAF_MAX_KEYS:
            raise ValueError("corrupt leaf page: too many keys")
        keys, values = [], []
        pos = LEAF_HEADER_SIZE
        for _ in range(n):
            (key,) = struct.unpack_from(KEY_FORMAT, data, pos)
            keys.append(key)
            values.append(bytes(data[pos + KEY_SIZE : pos + LEAF_CELL_SIZE]))
            pos += LEAF_CELL_SIZE
        return LeafPage(keys, values, next_leaf)

    if node_type == INTERNAL:
        _, n = struct.unpack_from(INTERNAL_HEADER, data, 0)
        if n > INTERNAL_MAX_KEYS:
            raise ValueError("corrupt internal page: too many keys")
        children = list(struct.unpack_from(f"<{n + 1}I", data, INTERNAL_HEADER_SIZE))
        keys_start = INTERNAL_HEADER_SIZE + 4 * (n + 1)
        keys = list(struct.unpack_from(f"<{n}I", data, keys_start))
        return InternalPage(keys, children)

    raise ValueError(f"unknown page type: {node_type}")