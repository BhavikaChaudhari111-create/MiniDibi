from dataclasses import dataclass, field

from minidb.tokenizer import tokenize


class ParseError(Exception):
    pass


# ---------- statement objects ----------

@dataclass
class Condition:
    column: str
    op: str       # =, !=, <, >, <=, >=
    value: object


@dataclass
class CreateTable:
    table: str
    columns: list  # list of (name, type) like [("id", "INT"), ("name", "TEXT")]


@dataclass
class Insert:
    table: str
    values: list


@dataclass
class Select:
    table: str
    where: list = field(default_factory=list)  # conditions joined by AND


@dataclass
class Update:
    table: str
    assignments: list  # list of (column, value)
    where: list = field(default_factory=list)


@dataclass
class Delete:
    table: str
    where: list = field(default_factory=list)


@dataclass
class Begin:
    pass


@dataclass
class Commit:
    pass


@dataclass
class Rollback:
    pass


# ---------- the parser ----------

COMPARISONS = {"=", "!=", "<>", "<", ">", "<=", ">="}


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    # helpers
    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self):
        tok = self.peek()
        if tok is None:
            raise ParseError("Unexpected end of statement")
        self.pos += 1
        return tok

    def describe(self, tok):
        return "end of statement" if tok is None else f"{tok.value!r} at position {tok.pos}"

    def expect_keyword(self, word):
        tok = self.peek()
        if tok is None or tok.type != "KEYWORD" or tok.value != word:
            raise ParseError(f"Expected {word}, found {self.describe(tok)}")
        self.pos += 1

    def expect_symbol(self, sym):
        tok = self.peek()
        if tok is None or tok.type != "SYMBOL" or tok.value != sym:
            raise ParseError(f"Expected {sym!r}, found {self.describe(tok)}")
        self.pos += 1

    def expect_ident(self):
        tok = self.peek()
        if tok is None or tok.type != "IDENT":
            raise ParseError(f"Expected a name, found {self.describe(tok)}")
        self.pos += 1
        return tok.value

    def expect_value(self):
        tok = self.peek()
        if tok is None or tok.type not in ("NUMBER", "STRING"):
            raise ParseError(f"Expected a number or string, found {self.describe(tok)}")
        self.pos += 1
        return tok.value

    def at_keyword(self, word):
        tok = self.peek()
        return tok is not None and tok.type == "KEYWORD" and tok.value == word

    def at_symbol(self, sym):
        tok = self.peek()
        return tok is not None and tok.type == "SYMBOL" and tok.value == sym

    # entry point
    def parse(self):
        tok = self.peek()
        if tok is None:
            raise ParseError("Empty statement")
        if tok.type != "KEYWORD":
            raise ParseError(f"Statement cannot start with {self.describe(tok)}")

        handlers = {
            "CREATE": self.parse_create,
            "INSERT": self.parse_insert,
            "SELECT": self.parse_select,
            "UPDATE": self.parse_update,
            "DELETE": self.parse_delete,
            "BEGIN": lambda: self._simple(Begin),
            "COMMIT": lambda: self._simple(Commit),
            "ROLLBACK": lambda: self._simple(Rollback),
        }
        handler = handlers.get(tok.value)
        if handler is None:
            raise ParseError(f"Statement cannot start with {tok.value}")
        statement = handler()

        if self.at_symbol(";"):
            self.pos += 1
        if self.peek() is not None:
            raise ParseError(f"Unexpected {self.describe(self.peek())} after end of statement")
        return statement

    def _simple(self, cls):
        self.pos += 1
        return cls()

    # statements
    def parse_create(self):
        self.expect_keyword("CREATE")
        self.expect_keyword("TABLE")
        table = self.expect_ident()
        self.expect_symbol("(")
        columns = []
        while True:
            name = self.expect_ident()
            tok = self.next()
            if tok.type != "KEYWORD" or tok.value not in ("INT", "TEXT"):
                raise ParseError(f"Expected INT or TEXT, found {self.describe(tok)}")
            columns.append((name, tok.value))
            if self.at_symbol(","):
                self.pos += 1
                continue
            break
        self.expect_symbol(")")
        return CreateTable(table, columns)

    def parse_insert(self):
        self.expect_keyword("INSERT")
        self.expect_keyword("INTO")
        table = self.expect_ident()
        self.expect_keyword("VALUES")
        self.expect_symbol("(")
        values = [self.expect_value()]
        while self.at_symbol(","):
            self.pos += 1
            values.append(self.expect_value())
        self.expect_symbol(")")
        return Insert(table, values)

    def parse_select(self):
        self.expect_keyword("SELECT")
        self.expect_symbol("*")
        self.expect_keyword("FROM")
        table = self.expect_ident()
        return Select(table, self.parse_where())

    def parse_update(self):
        self.expect_keyword("UPDATE")
        table = self.expect_ident()
        self.expect_keyword("SET")
        assignments = []
        while True:
            column = self.expect_ident()
            self.expect_symbol("=")
            assignments.append((column, self.expect_value()))
            if self.at_symbol(","):
                self.pos += 1
                continue
            break
        return Update(table, assignments, self.parse_where())

    def parse_delete(self):
        self.expect_keyword("DELETE")
        self.expect_keyword("FROM")
        table = self.expect_ident()
        return Delete(table, self.parse_where())

    def parse_where(self):
        conditions = []
        if not self.at_keyword("WHERE"):
            return conditions
        self.pos += 1
        while True:
            column = self.expect_ident()
            tok = self.next()
            if tok.type != "SYMBOL" or tok.value not in COMPARISONS:
                raise ParseError(f"Expected a comparison like =, found {self.describe(tok)}")
            op = "!=" if tok.value == "<>" else tok.value
            conditions.append(Condition(column, op, self.expect_value()))
            if self.at_keyword("AND"):
                self.pos += 1
                continue
            break
        return conditions


def parse(text):
    """Turn SQL text into a statement object."""
    return Parser(tokenize(text)).parse()