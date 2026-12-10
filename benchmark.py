import os
import sqlite3
import time

from minidb.disk_btree import DiskBTree
from minidb.executor import Executor

N = 5000


def clean(path):
    for p in (path, path + "-wal", path + "-journal"):
        if os.path.exists(p):
            os.remove(p)


def bench_minidb():
    path = "bench_mini.db"
    clean(path)
    tree = DiskBTree(path)
    ex = Executor(tree)
    ex.execute("CREATE TABLE users (id INT, name TEXT, email TEXT)")

    t = time.perf_counter()
    ex.execute("BEGIN")
    for i in range(N):
        ex.execute(f"INSERT INTO users VALUES ({i}, 'user{i}', 'user{i}@mail.com')")
    ex.execute("COMMIT")
    insert_time = time.perf_counter() - t

    t = time.perf_counter()
    for i in range(0, N, 5):
        ex.execute(f"SELECT * FROM users WHERE id = {i}")
    lookup_time = time.perf_counter() - t

    t = time.perf_counter()
    rows = ex.execute("SELECT * FROM users").rows
    scan_time = time.perf_counter() - t
    assert len(rows) == N

    height = tree.height()
    tree.close()
    size = os.path.getsize(path)
    clean(path)
    return insert_time, lookup_time, scan_time, height, size


def bench_sqlite():
    path = "bench_sqlite.db"
    clean(path)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")

    t = time.perf_counter()
    for i in range(N):
        con.execute("INSERT INTO users VALUES (?, ?, ?)", (i, f"user{i}", f"user{i}@mail.com"))
    con.commit()
    insert_time = time.perf_counter() - t

    t = time.perf_counter()
    for i in range(0, N, 5):
        con.execute("SELECT * FROM users WHERE id = ?", (i,)).fetchall()
    lookup_time = time.perf_counter() - t

    t = time.perf_counter()
    rows = con.execute("SELECT * FROM users").fetchall()
    scan_time = time.perf_counter() - t
    assert len(rows) == N

    con.close()
    size = os.path.getsize(path)
    clean(path)
    return insert_time, lookup_time, scan_time, size


if __name__ == "__main__":
    mi, ml, ms, height, msize = bench_minidb()
    si, sl, ss, ssize = bench_sqlite()
    print(f"{N} rows, one transaction for the inserts, {N // 5} id lookups\n")
    print(f"{'':16}{'MiniDibi':>12}{'sqlite3':>12}")
    print(f"{'insert (s)':16}{mi:>12.3f}{si:>12.3f}")
    print(f"{'lookups (s)':16}{ml:>12.3f}{sl:>12.3f}")
    print(f"{'full scan (s)':16}{ms:>12.3f}{ss:>12.3f}")
    print(f"{'file size (KB)':16}{msize // 1024:>12}{ssize // 1024:>12}")
    print(f"\nMiniDibi B+tree height: {height}")