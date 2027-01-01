# Insert rows in one transaction

What makes SQLite slow is the commit, which waits for the disk. Inserting 500 rows with one commit at the end was @@ratio: 500 rows, execute, one commit@@ faster than committing after each row. `executemany` is a smaller step on top of that: with 50,000 rows it was @@ratio: 50,000 rows, executemany@@ faster than calling `execute` in a loop.

```python
with database:  # commits at the end, or rolls back on an error
    database.executemany("INSERT INTO user VALUES (?, ?)", rows)
```

`with database:` doesn't begin a transaction. A connection does that by itself if you opened it with the default settings or `autocommit=False`. With `autocommit=True` or `isolation_level=None` the same code commits every row (@@time: 500 rows, the same with autocommit=True@@ instead of @@time: 500 rows, executemany@@) and keeps the first rows after an error. Run `BEGIN` and `COMMIT` yourself there.

In other databases each commit is also a trip over the network.

## Use it when

- You write more than a few rows at a time.
- You have a generator. `executemany` accepts any iterable and takes the rows one by one.

## Don't use it when

- Each row must survive a crash by itself, such as a payment. Then each one needs its commit.
- The transaction would stay open for more than a few seconds. Other writers wait for 5 seconds (`timeout=`) and then fail with `database is locked`. Without a write-ahead log, a transaction that outgrows SQLite's cache stops readers as well. Commit every few thousand rows.

If many small commits are unavoidable, use a [write-ahead log](../sqlite-wal/README.md). With 500 commits of one row it was about 8× faster than the default, and about 60× with `PRAGMA synchronous=NORMAL`, which can lose the last commits in a power failure.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `execute() and commit() for each row` | 218 ms ±8% | baseline |
| default | `execute() for each row, one commit()` | 1.74 ms ±6% | 125.13× faster |
| default | `executemany(), one commit()` | 1.48 ms ±7% | 147.25× faster |
| default + JIT | `execute() and commit() for each row` | 227 ms ±6% | baseline |
| default + JIT | `execute() for each row, one commit()` | 1.7 ms ±7% | 133.20× faster |
| default + JIT | `executemany(), one commit()` | 1.55 ms ±8% | 146.10× faster |
| free-threaded | `execute() and commit() for each row` | 236 ms ±5% | baseline |
| free-threaded | `execute() for each row, one commit()` | 1.63 ms ±5% | 144.77× faster |
| free-threaded | `executemany(), one commit()` | 1.54 ms ±8% | 153.04× faster |

Each run creates a new database file. The time of a commit depends on the disk, so the ratio on your machine will differ.

## Sources

- [`sqlite3`: transaction control](https://docs.python.org/3.15/library/sqlite3.html#transaction-control)
- [`Cursor.executemany`](https://docs.python.org/3.15/library/sqlite3.html#sqlite3.Cursor.executemany)
