import sys

from minidb.btree import DuplicateKeyError
from minidb.disk_btree import DiskBTree


def handle_insert(tree, parts):
    if len(parts) != 4:
        print("Usage: insert <id> <username> <email>")
        return
    try:
        row_id = int(parts[1])
    except ValueError:
        print("Error: id must be a number")
        return
    try:
        tree.insert(row_id, parts[2], parts[3])
        print("Inserted.")
    except DuplicateKeyError:
        print(f"Error: id {row_id} already exists")
    except ValueError as e:
        print(f"Error: {e}")


def handle_select(tree, parts):
    if len(parts) == 1:
        count = 0
        for _, row in tree.scan():
            print(row)
            count += 1
        print(f"({count} rows)")
    elif len(parts) == 2:
        try:
            row_id = int(parts[1])
        except ValueError:
            print("Error: id must be a number")
            return
        row = tree.search(row_id)
        print(row if row is not None else "Not found.")
    else:
        print("Usage: select  OR  select <id>")


def handle_btree(tree):
    print(f"Tree height: {tree.height()}   Rows: {tree.num_rows}")


def main():
    filename = sys.argv[1] if len(sys.argv) > 1 else "mydb.db"
    tree = DiskBTree(filename)
    print(f"MiniDibi opened '{filename}'. Commands: insert, select, .btree, .exit")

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
                handle_insert(tree, parts)
            elif command == "select":
                handle_select(tree, parts)
            elif command == ".btree":
                handle_btree(tree)
            else:
                print(f"Unrecognized command: {command}")
    finally:
        tree.close()
        print("Bye!")


if __name__ == "__main__":
    main()