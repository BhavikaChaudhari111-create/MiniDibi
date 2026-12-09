from bisect import bisect_left, bisect_right


class DuplicateKeyError(Exception):
    pass


class LeafNode:
    is_leaf = True

    def __init__(self):
        self.keys = []
        self.values = []
        self.next = None  # next leaf to the right


class InternalNode:
    is_leaf = False

    def __init__(self):
        self.keys = []
        self.children = []  # always len(keys) + 1 children


class BTree:
    """
    Rule for internal nodes:
      children[i]   holds keys <  keys[i]
      children[i+1] holds keys >= keys[i]
    """

    def __init__(self, max_keys=4):
        if max_keys < 3:
            raise ValueError("max_keys must be at least 3")
        self.max_keys = max_keys
        self.root = LeafNode()

    # ---------- search ----------

    def _find_leaf(self, key):
        node = self.root
        while not node.is_leaf:
            node = node.children[bisect_right(node.keys, key)]
        return node

    def search(self, key):
        leaf = self._find_leaf(key)
        i = bisect_left(leaf.keys, key)
        if i < len(leaf.keys) and leaf.keys[i] == key:
            return leaf.values[i]
        return None

    # ---------- insert ----------

    def insert(self, key, value):
        result = self._insert(self.root, key, value)
        if result is not None:
            # The root itself split, so the tree grows one level taller
            separator, right = result
            new_root = InternalNode()
            new_root.keys = [separator]
            new_root.children = [self.root, right]
            self.root = new_root

    def _insert(self, node, key, value):
        """Insert into this subtree.
        Returns None, or (separator, new_right_node) if this node split."""
        if node.is_leaf:
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                raise DuplicateKeyError(f"Key {key} already exists")
            node.keys.insert(i, key)
            node.values.insert(i, value)
            if len(node.keys) > self.max_keys:
                return self._split_leaf(node)
            return None

        i = bisect_right(node.keys, key)
        result = self._insert(node.children[i], key, value)
        if result is None:
            return None

        # The child split: add its new signpost and new sibling here
        separator, right = result
        node.keys.insert(i, separator)
        node.children.insert(i + 1, right)
        if len(node.keys) > self.max_keys:
            return self._split_internal(node)
        return None

    def _split_leaf(self, node):
        mid = len(node.keys) // 2
        right = LeafNode()
        right.keys = node.keys[mid:]
        right.values = node.values[mid:]
        node.keys = node.keys[:mid]
        node.values = node.values[:mid]
        right.next = node.next
        node.next = right
        # The separator is COPIED up (the key stays in the leaf)
        return right.keys[0], right

    def _split_internal(self, node):
        mid = len(node.keys) // 2
        separator = node.keys[mid]
        right = InternalNode()
        right.keys = node.keys[mid + 1 :]
        right.children = node.children[mid + 1 :]
        node.keys = node.keys[:mid]
        node.children = node.children[: mid + 1]
        # The separator is MOVED up (it leaves this node)
        return separator, right

    # ---------- range scan ----------

    def scan(self, start=None, end=None):
        """Yield (key, value) in sorted order. start and end are inclusive."""
        if start is None:
            node = self.root
            while not node.is_leaf:
                node = node.children[0]
        else:
            node = self._find_leaf(start)

        while node is not None:
            for key, value in zip(node.keys, node.values):
                if start is not None and key < start:
                    continue
                if end is not None and key > end:
                    return
                yield key, value
            node = node.next

    # ---------- debugging helpers ----------

    def height(self):
        h = 1
        node = self.root
        while not node.is_leaf:
            node = node.children[0]
            h += 1
        return h

    def dump(self):
        """Return a text picture of the tree."""
        lines = []

        def walk(node, depth):
            pad = "  " * depth
            if node.is_leaf:
                lines.append(f"{pad}Leaf     {node.keys}")
            else:
                lines.append(f"{pad}Internal {node.keys}")
                for child in node.children:
                    walk(child, depth + 1)

        walk(self.root, 0)
        return "\n".join(lines)

    def validate(self):
        """Raise AssertionError if any B-tree rule is broken."""
        leaf_depths = set()

        def check(node, low, high, depth, is_root):
            assert node.keys == sorted(node.keys), "keys not sorted"
            assert len(node.keys) <= self.max_keys, "node too full"
            if not is_root:
                assert len(node.keys) >= self.max_keys // 2, "node too empty"
            for k in node.keys:
                if low is not None:
                    assert k >= low, "key below allowed range"
                if high is not None:
                    assert k < high, "key above allowed range"
            if node.is_leaf:
                leaf_depths.add(depth)
                return
            assert len(node.children) == len(node.keys) + 1, "bad child count"
            bounds = [low] + node.keys + [high]
            for i, child in enumerate(node.children):
                check(child, bounds[i], bounds[i + 1], depth + 1, False)

        check(self.root, None, None, 0, True)
        assert len(leaf_depths) == 1, "leaves are at different depths"