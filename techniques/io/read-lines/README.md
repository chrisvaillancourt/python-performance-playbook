# Loop over the file object to read lines

`for line in file` is fast, and it holds one line at a time. The alternatives that load everything first were slower: `readlines()` took @@ratio: line by line, readlines, slower@@ as long and `read_text().splitlines()` @@ratio: line by line, read_text().splitlines(), slower@@. Opening the file in binary mode was @@ratio: line by line, binary file@@ faster, because the bytes don't have to be decoded and checked for line endings. The gain was @@ratio: one ü in each line, binary file@@ with one `ü` in each line, and @@ratio: lines end in \r\n, binary file@@ with Windows line endings. `mmap` was no shortcut: reading lines from it was slower than reading them from the binary file.

```python
with open(path, encoding="utf-8") as file:
    for line in file:
        handle(line)

with open(path, "rb") as file:  # when you can work on bytes
    errors = [line for line in file if b" ERROR " in line]
```

UTF-8 is the default encoding everywhere since Python 3.15, so `encoding="utf-8"` is only needed for older versions.

## Use it when

- Text mode: whenever you need `str`.
- Binary mode: you filter lines and decode only the few that match, or a parser accepts bytes, as `json.loads` does.

## Don't use it when

- The file may come from Windows and your code looks at the end of a line. Binary mode leaves `\r\n` as it is, where text mode makes it `\n`. Call `line.rstrip(b"\r\n")` first.
- You need the whole text anyway. `path.read_text()` is simplest, and `read_bytes()` was @@ratio: all at once, read_bytes@@ faster if bytes will do.
- You search a large file at a few places. `mmap` is good at that: it loads only the parts you touch, and `data.find(b"...")` works on it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| line by line | `for line in text file` | 1.12 ms ±1%, baseline | 1 ms ±1%, baseline | 1.27 ms ±2%, baseline |
| line by line | `for line in binary file` | 717 µs ±5%, 1.57× faster | 623 µs ±1%, 1.61× faster | 826 µs ±3%, 1.54× faster |
| line by line | `text file.readlines()` | 1.37 ms ±2%, 1.22× slower | 1.25 ms ±1%, 1.24× slower | 1.45 ms ±1%, 1.14× slower |
| line by line | `read_text().splitlines()` | 2.26 ms ±2%, 2.01× slower | 2.16 ms ±1%, 2.15× slower | 2.16 ms ±1%, 1.70× slower |
| line by line | `mmap.readline()` | 961 µs ±1%, 1.17× faster | 793 µs ±2%, 1.26× faster | 1.1 ms ±16%, within noise |
| all at once | `path.read_text()` | 563 µs ±3%, baseline | 553 µs ±1%, baseline | 350 µs ±2%, baseline |
| all at once | `path.read_bytes()` | 124 µs ±4%, 4.54× faster | 124 µs ±2%, 4.45× faster | 130 µs ±5%, 2.70× faster |

The file has 20,000 lines of about 80 bytes and is in the page cache.

## Sources

- [`open`](https://docs.python.org/3.15/builtins/functions.html#open), [`mmap`](https://docs.python.org/3.15/library/mmap.html)
- [PEP 686, Make UTF-8 mode default](https://peps.python.org/pep-0686/)
