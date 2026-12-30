# Search a large file with `mmap`, or in large chunks

Finding one line near the end of a log of 174 MiB took 299 ms with a loop over the lines. Searching the bytes with `mmap` was 2.48× faster, because Python no longer makes an object for each line. Reading the file in pieces of 1 MiB and searching those was as fast. `grep` was the fastest, 3.65×, with its start included.

If you look for several texts in the same file, the gain grows, because the loop has to test all of them on each line. For ten lines, `mmap` was 5.37× faster.

```python
with open(path, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
    position = data.find(b"id=8f3a")
    line = data[data.rfind(b"\n", 0, position) + 1 : data.find(b"\n", position)]
```

The text may be missing, and then `find` returns -1. In a log that is still being written, the last line may have no line break yet. `line_around` in [bench.py](bench.py) handles both, and `by_chunk` shows how to carry a line over from one piece to the next.

## Use it when

- You look for a few fixed strings in a file of hundreds of megabytes.

## Don't use it when

- You need every line anyway. [Read it line by line](../read-lines/README.md).
- The file can get truncated while you read it, for example when a log is rotated. Touching a mapped page that no longer exists ends the whole process with a bus error. Read pieces of 1 MiB instead.
- Other threads or an event loop have to go on meanwhile. `mmap.find` keeps the GIL until it is done, also while it waits for the disk. Reading in pieces lets others run in between.
- The file may be empty. `mmap` raises a `ValueError` for that.
- The file is compressed, or it is a pipe.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 299 ms ±3%, baseline |
| one line, near the end | `path.read_bytes().find` | 159 ms ±8%, 1.88× faster |
| one line, near the end | `mmap.find` | 121 ms ±8%, 2.48× faster |
| one line, near the end | `read 1 MiB at a time, find` | 121 ms ±4%, 2.47× faster |
| one line, near the end | `grep -m 1 -F` | 81.9 ms ±2%, 3.65× faster |
| ten lines, spread over the file | `for line in file` | 3.5 s ±19%, baseline |
| ten lines, spread over the file | `path.read_bytes().find` | 747 ms ±9%, 4.68× faster |
| ten lines, spread over the file | `mmap.find` | 651 ms ±6%, 5.37× faster |
| one line, near the end, not in the cache | `for line in file` | 359 ms ±17%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 183 ms ±8%, 1.96× faster |
| one line, near the end, not in the cache | `mmap.find` | 122 ms ±2%, 2.94× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 127 ms ±7%, 2.82× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 126 ms ±5%, 2.84× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten lines, spread over the file | `for line in file` | 131 KiB |
| ten lines, spread over the file | `path.read_bytes().find` | 174 MiB |
| ten lines, spread over the file | `mmap.find` | 131 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |

The file has two million lines. "Not in the cache" means that Linux was told to forget it before each search. The disk of this machine then delivered more than 1 GB/s, so little changed. On a slow disk, waiting for the data takes most of the time, and the way to search matters less.

`tracemalloc` sees only what Python allocates. Mapped pages and the memory of `grep` aren't part of the second table, and the system can take back mapped pages whenever it needs the memory.

## Sources

- [`mmap`](https://docs.python.org/3.15/library/mmap.html)
- [`Modules/mmapmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/mmapmodule.c), where the search doesn't release the GIL
