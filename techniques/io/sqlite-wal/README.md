# Use a write-ahead log for many small SQLite commits

Two settings make small commits much cheaper. For 500 commits of one row, `PRAGMA journal_mode=WAL` alone was 7.69× faster than SQLite's default. Together with `PRAGMA synchronous=NORMAL` it was 60.21× faster, but then a power failure can undo the last commits. With 100 rows in each commit, the gains shrink to 4.55× and 8.62×.

**What `NORMAL` can lose:** after a power failure or a crash of the operating system, the last commits may be gone, although `commit()` had returned. The database stays consistent, and a crash of only your program loses nothing. That is what the [SQLite documentation](https://sqlite.org/pragma.html#pragma_synchronous) promises. A test here kills a process right after its commits and finds all of them. The power failure isn't tested. If a commit must never disappear, use the write-ahead log and leave `synchronous` at `FULL`.

There is no reason to use `synchronous=OFF` for its speed. It was slower than the write-ahead log with `NORMAL` for small commits, and a power failure can corrupt the database.

```python
database = sqlite3.connect("app.db")
(mode,) = database.execute("PRAGMA journal_mode=WAL").fetchone()
if mode != "wal":  # SQLite answers with the mode it really uses, and raises no error
    raise RuntimeError(f"no write-ahead log here, but {mode}")
database.execute("PRAGMA synchronous=NORMAL")  # on every connection
```

`journal_mode=WAL` is stored in the file: set it once, and every later connection uses it. `synchronous` isn't. It goes back to `FULL` with each new connection, so set it every time.

With `sqlite3.connect(..., autocommit=False)`, a transaction is always open, and both statements fail inside one. Set `database.autocommit = True` first and switch back afterwards.

## Use it when

- You need many small commits, because rows arrive one at a time and must be saved or visible to others at once.
- Some processes read while another one writes. With a write-ahead log, they don't block each other.

## Don't use it when

- You can group the rows. [One transaction for all of them](../sqlite-inserts/README.md) is the bigger win, and safe with any setting.
- The file is on a network drive. The processes share memory through a file, so all of them must run on the same machine.
- You copy the database file while it is open. Recent commits are in `app.db-wal` beside it. Use `Connection.backup()`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| 500 commits of 1 row | `default` | 226 ms ±7%, baseline |
| 500 commits of 1 row | `synchronous=OFF, for comparison` | 8.02 ms ±6%, 28.21× faster |
| 500 commits of 1 row | `journal_mode=WAL` | 29.4 ms ±13%, 7.69× faster |
| 500 commits of 1 row | `WAL and synchronous=NORMAL` | 3.76 ms ±25%, 60.21× faster |
| 50 commits of 10 rows | `default` | 21.3 ms ±9%, baseline |
| 50 commits of 10 rows | `synchronous=OFF, for comparison` | 1.01 ms ±3%, 21.15× faster |
| 50 commits of 10 rows | `journal_mode=WAL` | 3.44 ms ±12%, 6.20× faster |
| 50 commits of 10 rows | `WAL and synchronous=NORMAL` | 672 µs ±9%, 31.74× faster |
| 5 commits of 100 rows | `default` | 2.58 ms ±29%, baseline |
| 5 commits of 100 rows | `synchronous=OFF, for comparison` | 301 µs ±13%, 8.59× faster |
| 5 commits of 100 rows | `journal_mode=WAL` | 568 µs ±7%, 4.55× faster |
| 5 commits of 100 rows | `WAL and synchronous=NORMAL` | 300 µs ±6%, 8.62× faster |

Every variant inserts 500 rows into a database that stays open. The benchmark reads each setting back before it starts. SQLite 3.55.0, on an ext4 file system on the virtual disk of a cloud VM. It is mounted with `nobarrier`, so a commit doesn't wait until the disk has emptied its own cache. On a disk that does, the default and `FULL` are slower, and the gain from `NORMAL` is larger.

`synchronous` also has the setting `EXTRA`. SQLite recommends it for the default journal if a commit has to survive a power failure for certain. With a write-ahead log, `FULL` is enough.

## Sources

- [SQLite: `PRAGMA synchronous`](https://sqlite.org/pragma.html#pragma_synchronous)
- [SQLite: Write-Ahead Logging](https://sqlite.org/wal.html), with its [disadvantages](https://sqlite.org/wal.html#overview) and [checkpoints](https://sqlite.org/wal.html#ckpt)
- [`sqlite3`: transaction control](https://docs.python.org/3.15/library/sqlite3.html#transaction-control)
- [Tests](../../../tests/test_guide_apis.py) for what is stored in the file, `autocommit=False` and a killed process
