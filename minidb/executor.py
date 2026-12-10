from minidb.btree import DuplicateKeyError
from minidb.catalog import COLUMN_NAMES, REQUIRED_SCHEMA, Catalog, CatalogError
from minidb.disk_btree import DiskBTree
from minidb.parser import (
    Begin, Commit, CreateTable, Delete, Insert, Rollback, Select, Update, parse,
)

OPERATORS = {
    "=": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<": lambda a, b: a < b,
    ">": lambda a, b: a > b,
    "<=": lambda a, b: a <= b,
    ">=": lambda a, b: a >= b,
}


class ExecutionError(Exception):
    pass


class Result:
    def __init__(self, rows=None, message=""):
        self.rows = rows  # None for statements that return no rows
        self.message = message


class Executor:
    def __init__(self, tree, catalog=None):
        self.tree = tree
        self.catalog = catalog or Catalog()
        # Restore the table remembered in the database file
        if self.tree.table_name:
            self.catalog.tables[self.tree.table_name] = list(REQUIRED_SCHEMA)

    def execute(self, text):
        return self.run(parse(text))

    def run(self, stmt):
        if isinstance(stmt, CreateTable):
            if len(stmt.table.encode("utf-8")) > 32:
                raise ExecutionError("table name too long (max 32 bytes)")
            self.catalog.create_table(stmt.table, stmt.columns)
            self.tree.set_table_name(stmt.table)
            return Result(message=f"Table '{stmt.table}' created.")
        if isinstance(stmt, Insert):
            return self._insert(stmt)
        if isinstance(stmt, Select):
            return self._select(stmt)
        if isinstance(stmt, (Update, Delete, Begin, Commit, Rollback)):
            raise ExecutionError(f"{type(stmt).__name__.upper()} is not supported yet")
        raise ExecutionError(f"Cannot execute {stmt!r}")

    # ---------- INSERT ----------

    def _insert(self, stmt):
        self.catalog.require_table(stmt.table)
        if len(stmt.values) != len(COLUMN_NAMES):
            raise ExecutionError(
                f"Expected {len(COLUMN_NAMES)} values, got {len(stmt.values)}"
            )
        row_id, name, email = stmt.values
        if not isinstance(row_id, int):
            raise ExecutionError("id must be a number")
        if not isinstance(name, str) or not isinstance(email, str):
            raise ExecutionError("name and email must be text")
        try:
            self.tree.insert(row_id, name, email)
        except DuplicateKeyError:
            raise ExecutionError(f"id {row_id} already exists")
        except ValueError as e:
            raise ExecutionError(str(e))
        return Result(message="1 row inserted.")

    # ---------- SELECT ----------

    def _select(self, stmt):
        self.catalog.require_table(stmt.table)
        for cond in stmt.where:
            self.catalog.column_index(stmt.table, cond.column)

        id_conds = [c for c in stmt.where if c.column == "id"]

        # Fast path 1: id = value  -> direct B-tree lookup
        exact = [c for c in id_conds if c.op == "="]
        if exact:
            if not all(isinstance(c.value, int) for c in id_conds):
                raise ExecutionError("id must be compared with a number")
            row = self.tree.search(exact[0].value)
            rows = [row] if row is not None else []
        else:
            # Fast path 2: id range -> bounded leaf scan
            start, end = None, None
            for c in id_conds:
                if not isinstance(c.value, int):
                    raise ExecutionError("id must be compared with a number")
                if c.op == ">":
                    start = c.value + 1 if start is None else max(start, c.value + 1)
                elif c.op == ">=":
                    start = c.value if start is None else max(start, c.value)
                elif c.op == "<":
                    end = c.value - 1 if end is None else min(end, c.value - 1)
                elif c.op == "<=":
                    end = c.value if end is None else min(end, c.value)
            rows = [row for _, row in self.tree.scan(start, end)]

        # Re-check every condition on the candidate rows. This keeps the
        # result correct even when a fast path only narrowed the search.
        rows = [r for r in rows if self._matches(r, stmt.where)]
        return Result(rows=rows, message=f"({len(rows)} rows)")

    def _matches(self, row, conditions):
        for cond in conditions:
            index = COLUMN_NAMES.index(cond.column)
            actual = row[index]
            if type(actual) is not type(cond.value):
                raise ExecutionError(
                    f"Cannot compare column '{cond.column}' with {cond.value!r}"
                )
            if not OPERATORS[cond.op](actual, cond.value):
                return False
        return True