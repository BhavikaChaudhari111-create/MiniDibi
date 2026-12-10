# MiniDibi

A small relational database engine written from scratch in Python, using only
the standard library. It has a disk-based B+tree, a SQL parser, and ACID-style
transactions with a write-ahead log and crash recovery.

## Features

- **Pager**: the file is split into fixed 4 KB pages
- **B+tree on disk**: every node is one page; splits, range scans, lazy delete
- **SQL**: `CREATE TABLE`, `INSERT`, `SELECT ... WHERE`, `UPDATE`, `DELETE`,
  `BEGIN`, `COMMIT`, `ROLLBACK`
- **Query planning**: `id = x` uses a tree lookup, `id > x AND id < y` uses a
  bounded leaf scan, other columns fall back to a full scan
- **Transactions**: write-ahead log with a checksummed commit marker, replayed
  on startup after a crash
- **150 automated tests**, including fault injection at four crash points

## Architecture

```
SQL text
   |
tokenizer.py   text -> tokens
   |
parser.py      tokens -> statement objects
   |
executor.py    picks an access path, runs the statement, manages transactions
   |
disk_btree.py  B+tree: search, insert, split, delete, update, range scan
   |
node.py        leaf and internal node <-> 4 KB page bytes
   |
pager.py       page cache, write-ahead log, crash recovery
   |
mydb.db  +  mydb.db-wal
```

## Run it

```
python -m minidb.repl
```

```
minidb> CREATE TABLE users (id INT, name TEXT, email TEXT);
minidb> INSERT INTO users VALUES (1, 'ravi', 'ravi@mail.com');
minidb> SELECT * FROM users WHERE id = 1;
minidb> BEGIN;
minidb> DELETE FROM users;
minidb> ROLLBACK;
```

Run the tests with `pytest`.

## How crash safety works

1. Changes stay in memory until `COMMIT`.
2. `COMMIT` writes every changed page to `mydb.db-wal`, with a checksum and a
   commit marker, then calls `fsync`.
3. Only then are the pages copied into the main file and the log deleted.
4. On startup, a complete log is replayed. An incomplete or corrupt log is
   discarded, so a half-finished transaction disappears.

Tests simulate a crash before, during and after each step and check that the
database is always entirely before or entirely after the transaction.

## Benchmark (5,000 rows)

| | MiniDibi | sqlite3 |
|---|---|---|
| insert | 2.196 s | 0.025 s |
| 1,000 id lookups | 0.383 s | 0.092 s |
| full scan | 0.075 s | 0.007 s |

B+tree height for 5,000 rows: 3 levels. Total Coverage = 95% 

## Known limitations

- One table, with the fixed schema `(id INT, name TEXT, email TEXT)`
- One connection at a time (no locking or concurrency)
- Deleted rows don't free pages or rebalance the tree (lazy deletion)
- A failed statement inside an explicit `BEGIN` leaves the transaction open
- No `JOIN`, `ORDER BY` or secondary indexes

## What I learned

Page layouts and serialization with `struct`, B+tree splits, recursive descent
parsing, write-ahead logging, and testing with fault injection and random
comparison against a Python `dict`.