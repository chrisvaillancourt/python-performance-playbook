# Search a large file with `mmap`, or in large chunks

Finding one line near the end of a log of 174 MiB took @@time: one text, near the end, for line in file@@ with a loop over the lines. Searching the bytes with `mmap` was @@ratio: one text, near the end, mmap.find@@ faster, because Python no longer makes an object for each line. Reading the file in pieces of 1 MiB and searching those was @@ratio: one text, near the end, read 1 MiB at a time@@ faster. `grep` took @@time: one text, near the end, grep@@, its start included.

If you look for several texts, call `find` for each. For ten words, that was @@ratio: ten log words, mmap.find for each@@ faster than the loop, although it goes through the file several times. One regular expression for all of them can be much better or much worse, because `re` has to stop at every byte that one of the texts starts with:

- **All texts start with the same characters**, such as `id=`: the expression took @@time: ten texts that start the same, one pattern for all@@, against @@time: the same case, mmap.find for each@@ for ten times `find`.
- **They start with characters that each line has few of**, such as the capital letters of `ERROR` in a log: @@time: ten log words, one pattern for all@@ against @@time: the same case, mmap.find for each@@.
- **They start with common letters**: @@time: ten texts that start with common letters, one pattern for all@@ against @@time: the same case, mmap.find for each@@.

The package `google-re2` took @@time: lowest of the three google-re2 rows@@ to @@time: highest of the three@@ for these three cases.

```python
pattern = re.compile(b"|".join([re.escape(text) for text in texts]))
with open(path, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
    position = data.find(b"id=8f3a")  # one text
    if position >= 0:  # with -1, the next line would return the last line of the file
        line = data[data.rfind(b"\n", 0, position) + 1 : data.find(b"\n", position)]
    positions = [match.start() for match in pattern.finditer(data)]  # only if they start the same
```

In a log that is still being written, the last line may have no line break yet. `line_around` in [bench.py](bench.py) handles that, and `by_chunk` shows how to carry a line over from one piece to the next.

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
| one line, near the end | `for line in file` | 417 ms ±20%, baseline |
| one line, near the end | `path.read_bytes().find` | 165 ms ±6%, 2.53× faster |
| one line, near the end | `mmap.find` | 120 ms ±12%, 3.49× faster |
| one line, near the end | `read 1 MiB at a time, find` | 122 ms ±5%, 3.42× faster |
| one line, near the end | `grep -m 1 -F` | 79.5 ms ±1%, 5.25× faster |
| ten texts that start the same | `for line in file` | 1.9 s ±20%, baseline |
| ten texts that start the same | `for line in file, one pattern for all` | 368 ms ±3%, 5.17× faster |
| ten texts that start the same | `path.read_bytes().find` | 668 ms ±11%, 2.84× faster |
| ten texts that start the same | `mmap.find` | 610 ms ±11%, 3.11× faster |
| ten texts that start the same | `mmap, one pattern for all` | 176 ms ±1%, 10.78× faster |
| ten texts that start differently | `for line in file` | 1.34 s ±1%, baseline |
| ten texts that start differently | `for line in file, one pattern for all` | 2.18 s ±10%, 1.63× slower |
| ten texts that start differently | `path.read_bytes().find` | 651 ms ±8%, 2.05× faster |
| ten texts that start differently | `mmap.find` | 647 ms ±7%, 2.07× faster |
| ten texts that start differently | `mmap, one pattern for all` | 1.91 s ±1%, 1.43× slower |
| one line, near the end, not in the cache | `for line in file` | 333 ms ±2%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 179 ms ±7%, 1.86× faster |
| one line, near the end, not in the cache | `mmap.find` | 128 ms ±5%, 2.60× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 124 ms ±3%, 2.68× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 126 ms ±3%, 2.65× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten texts that start the same | `for line in file` | 131 KiB |
| ten texts that start the same | `for line in file, one pattern for all` | 133 KiB |
| ten texts that start the same | `path.read_bytes().find` | 174 MiB |
| ten texts that start the same | `mmap.find` | 131 KiB |
| ten texts that start the same | `mmap, one pattern for all` | 134 KiB |
| ten texts that start differently | `for line in file` | 131 KiB |
| ten texts that start differently | `for line in file, one pattern for all` | 133 KiB |
| ten texts that start differently | `path.read_bytes().find` | 174 MiB |
| ten texts that start differently | `mmap.find` | 131 KiB |
| ten texts that start differently | `mmap, one pattern for all` | 134 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |

The file has two million lines.

"Not in the cache" means that Linux was told to forget the file before each search, and [page_cache.py](page_cache.py) shows that it did. The disk of this machine then delivered 2 GB/s, so little changed. On a slow disk, waiting for the data takes most of the time, and the way to search matters less.

## Sources

- [`mmap`](https://docs.python.org/3.15/library/mmap.html)
- [`Lib/re/_compiler.py`](https://github.com/python/cpython/blob/3.15/Lib/re/_compiler.py), where `_compile_info` looks for a common start, or else for the set of first characters
- [`Modules/mmapmodule.c`](https://github.com/python/cpython/blob/3.15/Modules/mmapmodule.c), where the search doesn't release the GIL
