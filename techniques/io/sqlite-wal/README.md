# Use a write-ahead log for many small SQLite commits

Two settings make small commits much cheaper. For 500 commits of one row, `PRAGMA journal_mode=WAL` alone was about 8× faster than SQLite's default. Together with `PRAGMA synchronous=NORMAL` it was about 60× faster, but then a power failure can undo the last commits. With 100 rows in each commit, the gains shrink to 4.65× and 8.47×.

**What `NORMAL` can lose:** after a power failure or a crash of the operating system, the last commits may be gone, although `commit()` had returned. The database stays consistent, and a crash of only your program loses nothing. That is what the [SQLite documentation](https://sqlite.org/pragma.html#pragma_synchronous) promises. A test here kills a process right after its commits and finds all of them. The power failure isn't tested. If a commit must never disappear, use the write-ahead log and set `PRAGMA synchronous=FULL` yourself. That is the usual default, but SQLite can be built with another one.

**`PRAGMA synchronous=OFF`** looks like the fastest setting, but with it a power failure can corrupt the whole file. With the default journal it took 8.75 ms for the 500 small commits, more than the 3.87 ms of a write-ahead log with `NORMAL`. Together with a write-ahead log it took 2.14 ms. So on top of a write-ahead log, `OFF` saves another 1.7 ms for 500 commits, and gives up the safety of the file.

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

- You can group the rows. [One transaction for all of them](../sqlite-inserts/README.md) is the bigger win.
- The file is on a network drive. The processes share memory through a file, so all of them must run on the same machine.
- Several connections write at the same moment, and your SQLite still has the [WAL-reset bug](https://sqlite.org/wal.html#walresetbug), a rare one that can corrupt the database. It is fixed in 3.51.3 and later, and in 3.50.7 and 3.44.6. Check `sqlite3.sqlite_version`.
- Some connection always has a read transaction open. Then the log can't be emptied, and grows without limit.
- You copy the database file while it is open. Recent commits are in `app.db-wal` beside it. Use `Connection.backup()`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| 500 commits of 1 row | `default` | 237 ms ±12%, baseline |
| 500 commits of 1 row | `synchronous=OFF, for comparison` | 8.75 ms ±13%, 27.09× faster |
| 500 commits of 1 row | `journal_mode=WAL` | 30.4 ms ±26%, 7.80× faster |
| 500 commits of 1 row | `WAL and synchronous=NORMAL` | 3.87 ms ±8%, 61.25× faster |
| 500 commits of 1 row | `WAL and synchronous=OFF, for comparison` | 2.14 ms ±14%, 110.72× faster |
| 50 commits of 10 rows | `default` | 20 ms ±9%, baseline |
| 50 commits of 10 rows | `synchronous=OFF, for comparison` | 1.25 ms ±20%, 15.98× faster |
| 50 commits of 10 rows | `journal_mode=WAL` | 3.19 ms ±9%, 6.28× faster |
| 50 commits of 10 rows | `WAL and synchronous=NORMAL` | 673 µs ±7%, 29.80× faster |
| 50 commits of 10 rows | `WAL and synchronous=OFF, for comparison` | 443 µs ±11%, 45.28× faster |
| 5 commits of 100 rows | `default` | 2.62 ms ±9%, baseline |
| 5 commits of 100 rows | `synchronous=OFF, for comparison` | 312 µs ±14%, 8.42× faster |
| 5 commits of 100 rows | `journal_mode=WAL` | 565 µs ±6%, 4.65× faster |
| 5 commits of 100 rows | `WAL and synchronous=NORMAL` | 310 µs ±7%, 8.47× faster |
| 5 commits of 100 rows | `WAL and synchronous=OFF, for comparison` | 256 µs ±20%, 10.23× faster |

Every variant inserts 500 rows into a database that stays open. The benchmark reads each setting back before it starts. SQLite 3.55.0, on an ext4 file system on the virtual disk of a cloud VM. It is mounted with `nobarrier`, so a commit doesn't wait until the disk has emptied its own cache. On a disk that does, the default and `FULL` are slower, and the gain from `NORMAL` is larger.

Two other runs gave 7.42× and 7.69× for WAL with one row in each commit, and 56.74× and 60.21× with `NORMAL`.

`synchronous` also has the setting `EXTRA`. SQLite recommends it for the default journal if a commit has to survive a power failure for certain. With a write-ahead log, `FULL` is enough.

## Sources

- [SQLite: `PRAGMA synchronous`](https://sqlite.org/pragma.html#pragma_synchronous)
- [SQLite: Write-Ahead Logging](https://sqlite.org/wal.html), with its [disadvantages](https://sqlite.org/wal.html#overview) and [checkpoints](https://sqlite.org/wal.html#ckpt)
- [`sqlite3`: transaction control](https://docs.python.org/3.15/library/sqlite3.html#transaction-control)
- [Tests](../../../tests/test_guide_apis.py) for what is stored in the file, `autocommit=False` and a killed process
