import sys

from minidb.table import Table


def handle_insert(table, parts):
    if len(parts) != 4:
        print("Usage: insert <id> <username> <email>")
        return
    try:
        row_id = int(parts[1])
    except ValueError:
        print("Error: id must be a number")
        return
    try:
        table.insert(row_id, parts[2], parts[3])
        print("Inserted.")
    except ValueError as e:
        print(f"Error: {e}")


def handle_select(table):
    for row in table.select_all():
        print(row)
    print(f"({table.num_rows} rows)")


def main():
    filename = sys.argv[1] if len(sys.argv) > 1 else "mydb.db"
    table = Table(filename)
    print(f"MiniDibi opened '{filename}'. Commands: insert, select, .exit")

    try:
        while True:
            try:
                line = input("minidb> ").strip()
            except EOFError:
                break
            if not line:
                continue

            parts = line.split()
            command = parts[0].lower()

            if command == ".exit":
                break
            elif command == "insert":
                handle_insert(table, parts)
            elif command == "select":
                handle_select(table)
            else:
                print(f"Unrecognized command: {command}")
    finally:
        table.close()
        print("Bye!")


if __name__ == "__main__":
    main()