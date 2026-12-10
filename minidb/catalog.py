class CatalogError(Exception):
    pass


# The one schema our fixed row format supports
REQUIRED_SCHEMA = [("id", "INT"), ("name", "TEXT"), ("email", "TEXT")]
COLUMN_NAMES = [name for name, _ in REQUIRED_SCHEMA]


class Catalog:
    def __init__(self):
        self.tables = {}  # table name -> list of (column, type)

    def create_table(self, name, columns):
        if name in self.tables:
            raise CatalogError(f"Table '{name}' already exists")
        if self.tables:
            raise CatalogError("Only one table is supported for now")
        if columns != REQUIRED_SCHEMA:
            raise CatalogError(
                "Only this schema is supported: "
                "(id INT, name TEXT, email TEXT)"
            )
        self.tables[name] = columns

    def require_table(self, name):
        if name not in self.tables:
            raise CatalogError(f"No such table: '{name}'")
        return self.tables[name]

    def column_index(self, table, column):
        columns = self.require_table(table)
        for i, (name, _) in enumerate(columns):
            if name == column:
                return i
        raise CatalogError(f"No such column: '{column}'")