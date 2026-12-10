import sys

from minidb.catalog import COLUMN_NAMES, CatalogError
from minidb.disk_btree import DiskBTree
from minidb.executor import ExecutionError, Executor
from minidb.parser import ParseError
from minidb.tokenizer import TokenizeError

HELP = """Type SQL ending with a semicolon:
  CREATE TABLE users (id INT, name TEXT, email TEXT);
  INSERT INTO users VALUES (1, 'ravi', 'ravi@mail.com');
  SELECT * FROM users;
  SELECT * FROM users WHERE id > 3 AND id < 10;
Commands: .help  .btree  .exit"""


def format_result(result):
    """Turn a Result into printable text."""
    if result.rows is None:
        return result.message
    lines = []
    if result.rows:
        table = [[str(v) for v in row] for row in result.rows]
        widths = [
            max(len(h), *(len(r[i]) for r in table))
            for i, h in enumerate(COLUMN_NAMES)
        ]
        lines.append(" | ".join(h.ljust(w) for h, w in zip(COLUMN_NAMES, widths)))
        lines.append("-+-".join("-" * w for w in widths))
        for r in table:
            lines.append(" | ".join(v.ljust(w) for v, w in zip(r, widths)))
    lines.append(result.message)
    return "\n".join(lines)


def run_sql(executor, text):
    """Run one SQL statement and return text to print. Never raises for user errors."""
    try:
        return format_result(executor.execute(text))
    except (TokenizeError, ParseError, CatalogError, ExecutionError) as e:
        return f"Error: {e}"


def main():
    filename = sys.argv[1] if len(sys.argv) > 1 else "mydb.db"
    tree = DiskBTree(filename)
    executor = Executor(tree)
    print(f"MiniDibi opened '{filename}'. Type .help for help.")

    buffer = ""
    try:
        while True:
            try:
                line = input("minidb> " if not buffer else "   ...> ")
            except EOFError:
                break

            # dot-commands only work at the start of a statement
            if not buffer and line.strip().startswith("."):
                command = line.strip().lower()
                if command == ".exit":
                    break
                elif command == ".help":
                    print(HELP)
                elif command == ".btree":
                    print(f"Tree height: {tree.height()}   Rows: {tree.num_rows}")
                else:
                    print(f"Unknown command: {command}")
                continue

            buffer = (buffer + " " + line).strip()
            if not buffer:
                continue
            if buffer.endswith(";"):
                print(run_sql(executor, buffer))
                buffer = ""
    finally:
        executor.abort_open_transaction()
        tree.close()
        print("Bye!")


if __name__ == "__main__":
    main()