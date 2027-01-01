# Findings: techniques/io and "APIs worth knowing"

All runs: 3.15.3, default build unless stated, minimum of 4 to 9 rounds with the variants taking turns. Scripts are in `SCRATCH/reviews/io/` and share `turns.py`. Timings quoted as "a / b" are two separate runs.

## 1. zstandard: swapping gzip for zstd drops the integrity check, and the note recommends it for backups

- **Where:** `zstandard`, "so there is no trade-off to weigh", and "Use it when: caches, logs, backups". GUIDE.md row "Compress with gzip" and the catalog row repeat the advice without a caveat.
- **Problem:** gzip always stores a CRC and checks it. `compression.zstd` writes no checksum unless you set `checksum_flag`. A damaged file then often decompresses into wrong data without an error.
- **Evidence:** `tar2.py` flips one bit at about 1,000 positions and reads the whole file:

  | Written with | Error | Wrong data, no error |
  |---|---|---|
  | `gzip.open`, `gzip.compress` | 1029 | 0 |
  | `zstd.open` | 338 | 663 |
  | `zstd.compress` | 357 | 644 |
  | either, with `checksum_flag: 1` | 1001 | 0 |

  On the note's own data (`zs.py`) 1502 of 2134 flips went unnoticed. The flag cost about 5% of the compression time (705 and 745 µs, one run). Documented at `CompressionParameter.checksum_flag`. `ck.py`: `zipfile` keeps its own CRC and isn't affected. Both formats check only at the end of the stream: reading one member with `tarfile` and stopping there missed most flips with gzip too (908 of 1002).
- **Status:** confirmed.
- **Fix:** add to the text: "zstd stores no checksum by default, so a damaged file can decompress into wrong data without an error. gzip always checks. For files you keep, turn it on: `zstd.compress(data, options={zstd.CompressionParameter.checksum_flag: 1})`. `zstd.open` and `tarfile.open(..., "w:zst")` take the same `options`." Delete "so there is no trade-off to weigh". In the last column of the GUIDE row: "For files you keep, set `checksum_flag`". Add a test to `tests/test_claims.py`.

## 2. sqlite-inserts: the recommended code is not one transaction on every connection

- **Where:** `with database:  # commits at the end, or rolls back on an error`. GUIDE.md row "Commit each inserted row".
- **Problem:** `with database:` never opens a transaction. On a connection with `isolation_level=None` or `autocommit=True` (3.12) every row is its own commit, and an error leaves the earlier rows in the table. The reader loses both the speed and the rollback, without an error.
- **Evidence:** `sq.py`, 500 rows, the note's snippet unchanged:

  | Connection | Time | Rows left after the third row fails |
  |---|---|---|
  | default | 0.88 / 0.74 ms | 0 |
  | `autocommit=False` | 0.94 / 0.75 ms | not tested |
  | `isolation_level=None` | 277 / 209 ms | 2 |
  | `autocommit=True` | 318 / 261 ms | 2 |

  The docs say the same: "The context manager neither implicitly opens a new transaction on entry nor closes the connection", and with `autocommit=True` it "does nothing".
- **Status:** confirmed.
- **Fix:** add "This needs a connection that opens transactions by itself: the default one, or `autocommit=False`. With `isolation_level=None` or `autocommit=True`, run `BEGIN` and `COMMIT` yourself, or each row is a commit again."

## 3. sqlite-inserts: other writers don't wait for a long transaction, they fail

- **Where:** "The transaction would stay open for minutes. Other writers wait for that long."
- **Problem:** they wait for `timeout`, 5 seconds by default, and then raise an error. In the default journal mode readers fail as well, once the transaction outgrows SQLite's cache.
- **Evidence:** `sq2.py`: "other writer after 5.0 s: database is locked". With 60,000 rows of 100 bytes uncommitted: "reader, large open transaction, after 5.0 s: database is locked". A reader during a small open transaction worked. `sqlite3.connect(..., timeout=5.0)` is in the docs.
- **Status:** confirmed.
- **Fix:** "Other connections wait 5 seconds (`timeout=`) and then fail with `database is locked`. Without a write-ahead log a large transaction blocks readers too."

## 4. directories: the ratios for a tree come from code that never makes a path

- **Where:** "To find files by name in a tree, `os.walk` was 3.75× faster than `Path.rglob`", and "`Path.walk()` ... 3.52×". GUIDE.md row "Use `Path.rglob` on a large tree" repeats both.
- **Problem:** `rglob` makes a `Path` for each match. The two `walk` variants in bench.py only add up `name.endswith(".txt")`. The snippet in the note does call `os.path.join`, so its reader gets less than the table promises.
- **Evidence:** `dirs.py`, same tree, each variant returns the list of matching paths (results asserted equal):

  | Variant | Against `rglob`, default | Free-threaded (one run) |
  |---|---|---|
  | `Path.walk`, `folder / name` | 1.62 / 1.60× | 1.55× |
  | `os.walk`, `os.path.join` (the note's snippet) | 2.30 / 2.26× | 2.29× |
  | `os.walk`, `f"{folder}/{name}"` | 3.53 / 3.49× | 3.42× |
  | count only, as in bench.py | 3.72 / 3.61× | 3.68× |

  In that tree every file matches. If one in 20 does (`dirs2.py`), both `walk` variants are a little over 2× faster.
- **Status:** confirmed.
- **Fix:** let all variants return the list of paths, add a case where few files match, and take the ratios in the text and in GUIDE.md from that. Also say that `rglob` returns matching folders too, and `walk` with `names` only files.

## 5. disabled-logging: 10.9× is the cost of turning one dict into text

- **Where:** "Passing the value as an argument was 10.9× faster." GUIDE.md: "Log with an f-string ... 10.9× when the level is off".
- **Problem:** the only value measured is a dict with four entries. For strings and integers, which most log calls carry, there is little to win. Nothing in the note says that the ratio depends on the value.
- **Evidence:** `log.py`, 1,000 disabled calls:

  | Value | f-string | as argument | Ratio |
  |---|---|---|---|
  | the note's dict | 870 / 842 µs | 82 / 81 µs | 10.7 / 10.4× |
  | `0.5` | 222 / 254 µs | 65 / 73 µs | 3.4 / 3.5× |
  | `12345` | 109 / 117 µs | 63 / 78 µs | 1.7 / 1.5× |
  | `"user1"` | 78 / 75 µs | 67 / 62 µs | 1.2 / 1.2× |
- **Status:** confirmed.
- **Fix:** add a case for a short string and an integer. Text: "10.9× faster for a small dict, and about 1.2× for a short string: what you save is turning the value into text." GUIDE: "10.9× for a dict, 1.2× for a short string".

## 6. timestamps: `strptime` is not the best choice for other formats

- **Where:** "The format is something else, such as `30/Dec/2026`. `strptime` is for that. If the same few dates come up again and again, put a cache around it." GUIDE.md: "Don't: The format isn't ISO 8601".
- **Problem:** with a fixed-width format you can rearrange the text and still use `fromisoformat`. The note's example, `30/Dec/2026`, is the date format of Apache logs, where this matters most.
- **Evidence:** `ts.py`, 1,000 texts, results asserted equal:

  | Format | Variant | Against `strptime` |
  |---|---|---|
  | `30/Dec/2026:12:00:00` | slices, a dict of months, `fromisoformat` | 13.2 / 13.5× |
  | `30/Dec/2026:12:00:00` | slices and `int()` into `datetime(...)` | 9.1 / 9.3× |
  | `2026/12/30 12:00:00` | `fromisoformat(text.replace("/", "-"))` | 26.6 / 27.3× |
- **Status:** confirmed.
- **Fix:** add the case to bench.py, and "For a fixed-width format, rearrange it: `fromisoformat(f"{t[7:11]}-{MONTHS[t[3:6]]}-{t[:2]}T{t[12:]}")`. Slices don't check the separators between the fields." Change the GUIDE row to "The format varies or isn't known".

## 7. timestamps: wrong cause, and `isoformat` is not a drop-in for `strftime`

- **Where:** "`strptime` ..., which interprets the format in Python on every call", and "Writing with `isoformat()` was 3.91× faster than `strftime`".
- **Problem:** (a) `Lib/_strptime.py` turns the format into a regular expression once and keeps it in `_regex_cache`. What runs on every call is the match and a Python loop over its groups. (b) `isoformat()`, the variant that was measured, writes microseconds when there are any and leaves them out when they are zero, so the width of the text varies. It writes UTC as `+00:00`, so the note's own example doesn't return the `Z` it started with.
- **Evidence:** the source; `isocost.py`: `2026-12-30T12:00:00.123456` against `2026-12-30T12:00:00`; `ts.py`: `...Z` comes back as `2026-12-30T12:00:00+00:00`. `isoformat(timespec="seconds")` was as fast as `isoformat()` (346 and 362 µs).
- **Status:** confirmed.
- **Fix:** "which matches a regular expression and goes through its groups in Python on every call". Measure `isoformat(timespec="seconds")`, and say that plain `isoformat()` adds microseconds only when they aren't zero and that UTC becomes `+00:00`, not `Z`.

## 8. zstandard: readers who must stay with gzip aren't told about the faster gzip

- **Where:** "Don't use it when: The other side only reads gzip." GUIDE.md: "The reader needs gzip".
- **Problem:** the package `isal` writes and reads the same format and is much faster. Here it even compressed faster than zstd.
- **Evidence:** `isal_t.py`, the note's data, outputs checked with the standard `gzip`:

  | Variant | Size | Compress | Decompress |
  |---|---|---|---|
  | `gzip` level 6 | 15.7% | 3.30 / 3.80 ms | 0.54 / 0.82 ms |
  | `isal.igzip` level 1 | 16.0% | 0.31 / 0.37 ms | 0.20 / 0.28 ms |
  | `zstd` level 1 | 13.9% | 0.54 / 0.61 ms | not tested |
  | `zstd` level 3 | 15.0% | 0.62 / 0.72 ms | 0.18 / 0.32 ms |

  That is 10× faster than `gzip` at its default level for nearly the same size. `isal` 1.9.1 has a wheel for 3.15 on Linux x86-64, and importing it on 3.15t left the GIL off.
- **Status:** confirmed on this processor. Not tried on ARM.
- **Fix:** add `isal` to bench.py, and "If the other side needs gzip, `igzip.compress` from the package `isal` writes the same format."

## 9. zstandard: "and smaller" holds for this data, not in general

- **Where:** GUIDE.md "2.14× to compress, 3.04× to decompress, and smaller", and the catalog: "Faster and smaller than gzip". The note itself says "on log lines".
- **Problem:** the default of `gzip` is level 6, and against that zstd's default was larger for three of eight kinds of data.
- **Evidence:** `zs.py`, sizes as a share of about 400 kB, gzip 6 against zstd 3: Python source 24.1% and 26.0%, CSV with random numbers 45.7% and 46.8%, a shared library 51.5% and 51.8%. Smaller with zstd: the note's log, JSON, hexadecimal text, `int32`, random floats. zstd was faster each time, and smaller than gzip level 1 each time.
- **Status:** confirmed.
- **Fix:** GUIDE: "2.14× to compress, 3.04× to decompress. On logs also smaller than gzip's default, on source code slightly larger". Catalog: "Faster than gzip at about the same size".

## 10. zstandard: "keep one `ZstdCompressor` in place of it" returns empty bytes if you follow it

- **Where:** "if you call `zstd.compress` for many small pieces, keep one `ZstdCompressor` in place of it".
- **Problem:** `compressor.compress(data)` only buffers by default. You get a finished frame only with `mode=ZstdCompressor.FLUSH_FRAME`, which this note doesn't mention.
- **Evidence:** `ZstdCompressor().compress(b"hello " * 20)` returned `b''`. The dictionaries note does show the argument.
- **Status:** confirmed.
- **Fix:** "... and call `compressor.compress(piece, compressor.FLUSH_FRAME)`".

## 11. pickle-buffers: 1.24 µs is the time of sending nothing

- **Where:** "A round trip ... took 3.95 ms in-band and 1.24 µs out-of-band, because nothing is copied." GUIDE.md: "No copies at all".
- **Problem:** the benchmark hands the same memory back inside one process. The note recommends the method for sockets and files, where the buffer still has to be written and read. And for a file, plain `pickle.dump(record, file)` and `pickle.load(file)` were as fast, without a format of your own.
- **Evidence:** `pick2.py`, the same 16 MiB record:

  | Channel | Variant | Time | Ratio |
  |---|---|---|---|
  | file in `/dev/shm` | `dumps`, write, read, `loads` | 20.9 / 20.3 ms | baseline |
  | file in `/dev/shm` | `pickle.dump`, `pickle.load` | 10.3 / 10.4 ms | 2.0 / 1.9× |
  | file in `/dev/shm` | out of band | 10.9 / 11.2 ms | 1.9 / 1.8× |
  | socket pair | in band | 21.4 / 19.1 ms | baseline |
  | socket pair | out of band | 8.0 / 5.4 ms | 2.7 / 3.6× |
- **Status:** confirmed.
- **Fix:** measure it through a socket and a file, and add `pickle.dump` to the file case. Text: "pickle itself copies nothing. Through a socket, where the data still has to travel, it was about 3× faster." GUIDE: "Pickle's own copies, about 3× through a socket". Add under "Don't use it when": "You write to a file. `pickle.dump(record, file)` avoids the extra copies by itself."

## 12. pickle-buffers: the record that comes back is not the one that went in

- **Where:** the snippet, `record = pickle.loads(data, buffers=buffers)`, and "NumPy arrays support this without `PickleBuffer`".
- **Problem:** `record["data"]` has the type of whatever you pass in `buffers`. With the snippet as written that is a `PickleBuffer`, which has no length and no index. bench.py has to wrap it in `memoryview` before it can call `len`. NumPy arrays come back read-only if the receiver passes `bytes`, and NumPy slices that aren't contiguous go in-band without a word.
- **Evidence:** `pick.py`: `len(d)` and `d[0]` raise `TypeError`, where in-band pickling returns a `bytearray`. `writeable` is `False` for arrays loaded from `bytes`. `array[:, ::2]` and `array[10:500, 10:500]` gave 0 buffers and a pickle of 4.0 and 1.9 MB.
- **Status:** confirmed.
- **Fix:** add "`record["data"]` is the object you passed in `buffers`. Receive into a `bytearray`, so that it has a length and NumPy arrays stay writable. A NumPy slice with gaps is still copied into the pickle."

## 13. directories: `Path.info` is missing

- **Where:** "`Path.iterdir()` and `is_file()`, which ask again for every file". GUIDE.md row "List a folder and test each path".
- **Problem:** since 3.14, `path.info.is_file()` uses what the listing already said. It is a one-word change that keeps `Path` objects. GUIDE.md lists the API in its catalog, but not here.
- **Evidence:** `dirs.py`, listing the files of a folder with 100 files, against `iterdir()` with `is_file()`: `p.info.is_file()` 2.08 / 2.10×, `scandir` with `Path(entry.path)` 2.75 / 2.79×, `scandir` with `entry.path` 6.07 / 6.20×.
- **Status:** confirmed.
- **Fix:** add the variant, and "If you want `Path` objects, `path.info.is_file()` (3.14) was 2.1× faster than `path.is_file()`". `info` keeps its first answer, so it can be out of date.

## 14. APIs worth knowing: "No import cost for type hints" is false

- **Where:** GUIDE.md, catalog row "Annotations evaluated on demand".
- **Problem:** the annotations aren't evaluated, but their code is still loaded and a function made for it. The row is marked "Works", which the page says makes no claim about speed.
- **Evidence:** `ann.py`, loading and running the bytecode of 300 small functions: 108 / 108 µs without annotations, 257 / 255 µs with them, 239 / 248 µs with `from __future__ import annotations`. The bytecode was 3.3 times as large. That is about 0.5 µs for each function.
- **Status:** confirmed.
- **Fix:** "Type hints aren't evaluated at import, and need no quotes".

## 15. APIs worth knowing: `os.process_cpu_count()` ignores container limits

- **Where:** GUIDE.md, catalog: "The number of CPUs you may use, not all that exist".
- **Problem:** it counts CPU affinity only. In a container limited with a CPU quota (`docker run --cpus=2`, a Kubernetes CPU limit) it still returns all CPUs of the host. That is where people size worker pools with it.
- **Evidence:** `Lib/os.py`: `return len(sched_getaffinity(0))`. The docs: "It can be less than `cpu_count()` depending on the CPU affinity."
- **Status:** confirmed from the source. Not run in a container with a quota.
- **Fix:** "The CPUs this process may run on. It doesn't see a container's CPU quota: set `PYTHON_CPU_COUNT` there".

## 16. APIs worth knowing: not every API in the catalog was run

- **Where:** GUIDE.md introduction: "every API in the catalog was run", and "'Works' means that tests/test_guide_apis.py uses the API and checks its result".
- **Problem:** no Python file in the repository uses `ProcessPoolExecutor.kill_workers()` ("Works"), `heapq.heapify_max` ("Measured") or `python -m pdb -p` (the row does say that only `remote_exec` was tested). The test of `terminate_workers` stops an idle pool and asserts nothing afterwards, while the row says "Stop work that hangs". `Path.info` is tested for its answer, not for "keep the file type from a listing".
- **Evidence:** grep over `techniques`, `tests`, `scripts` and `case-studies`. All 45 tests pass on both builds with no skips. `term.py`: both pool methods do stop a worker in `time.sleep(30)` at once, and the future raises `BrokenProcessPool`. `heapify_max` works.
- **Status:** confirmed. The APIs work, the statement about the tests is wrong.
- **Fix:** submit `time.sleep, 60`, call each of the two methods, and assert `BrokenProcessPool`. Add `heapify_max`. For `Path.info`, delete the file and assert that `info.is_file()` is still true. Change the introduction to "every API ... except `pdb -p`".

## 17. csv-rows: a blank line breaks both replacements

- **Where:** the snippet, and "Rows may be shorter than the header". GUIDE.md: "Rows vary in length".
- **Problem:** `DictReader` skips blank lines. `csv.reader` returns `[]` for them, so an empty line at the end of the file stops the program. Readers won't connect that with rows of varying length.
- **Evidence:** `csvt.py`, a file with one blank line: `DictReader` gives 12, the index raises `IndexError`, unpacking raises `ValueError`. `Lib/csv.py`: `while row == []: row = next(self.reader)`.
- **Status:** confirmed.
- **Fix:** `sum([int(row[amount]) for row in rows if row])`, and "`DictReader` skips blank lines, `csv.reader` returns `[]` for them".

## 18. write-lines: the join writes a line when there are none

- **Where:** `file.write("\n".join(lines) + "\n")`. GUIDE.md row "Write many short lines".
- **Problem:** for an empty list it writes `"\n"`, where the loop writes nothing. The batched version in the same snippet is right.
- **Evidence:** `wr.py`: `b'\n'` against `b''`.
- **Status:** confirmed.
- **Fix:** `file.write("".join([f"{line}\n" for line in lines]))`, to be measured, or "if `lines` can be empty, test for it first".

## 19. read-lines: binary mode keeps `\r\n`

- **Where:** "Opening the file in binary mode was 1.57× faster". GUIDE.md row "Read lines to filter them".
- **Problem:** text mode turns `\r\n` into `\n`, binary mode doesn't. A filter such as `line.endswith(b"ERROR\n")` then finds nothing in a file written on Windows, and decoded lines end in `\r\n`. The note doesn't say so.
- **Evidence:** the docs of `open` (`newline`). `lines.py`: for such a file binary mode was 2.6 / 2.4× faster, and with one `ü` in each line 2.0 / 2.0×, so 1.57× is the low end.
- **Status:** confirmed.
- **Fix:** add "Binary mode leaves `\r\n` as it is", and "the gain was larger for lines with `\r\n` or characters outside ASCII".

## Suspicion, to be measured

- **sqlite-inserts**, "`executemany` on top of that is a much smaller step (1.48 ms against 1.74 ms)". With 500 rows most of that time is creating the file and its commits. With 50,000 rows (`sq.py`) `executemany` was 1.3 to 1.8× faster than the loop in four measurements. A case with many rows would show the real difference.

## Notes without findings

`json-dump` (also checked with `indent` and `sort_keys`) and `path-strings`.
