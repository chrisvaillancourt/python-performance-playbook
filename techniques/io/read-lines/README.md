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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 9 of 33 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| line by line | `for line in text file` | 1.07 ms ±11%, baseline | 1 ms ±1%, baseline | 1.22 ms ±2%, baseline |
| line by line | `for line in binary file` | 621 µs ±3%, 1.73× faster | 574 µs ±10%, 1.75× faster | 828 µs ±19%, 1.47× faster |
| line by line | `text file.readlines()` | 1.34 ms ±14%, within noise | 1.19 ms ±1%, 1.19× slower | 1.44 ms ±8%, 1.18× slower |
| line by line | `read_text().splitlines()` | 2.28 ms ±3%, 2.12× slower | 2.15 ms ±1%, 2.14× slower | 2.3 ms ±12%, 1.89× slower |
| line by line | `mmap.readline()` | 871 µs ±1%, 1.23× faster | 741 µs ±8%, 1.36× faster | 1.07 ms ±20%, within noise |
| one `ü` in each line | `for line in text file` | 1.36 ms ±2%, baseline | 1.24 ms ±2%, baseline | 1.52 ms ±2%, baseline |
| one `ü` in each line | `for line in binary file` | 612 µs ±2%, 2.22× faster | 574 µs ±8%, 2.17× faster | 850 µs ±27%, 1.79× faster |
| lines end in `\r\n` | `for line in text file` | 1.78 ms ±3%, baseline | 1.72 ms ±1%, baseline | 1.91 ms ±1%, baseline |
| lines end in `\r\n` | `for line in binary file` | 630 µs ±1%, 2.82× faster | 557 µs ±1%, 3.10× faster | 768 µs ±1%, 2.49× faster |
| all at once | `path.read_text()` | 592 µs ±4%, baseline | 563 µs ±2%, baseline | 391 µs ±14%, baseline |
| all at once | `path.read_bytes()` | 124 µs ±1%, 4.79× faster | 124 µs ±3%, 4.53× faster | 133 µs ±16%, 2.94× faster |

The file has 20,000 lines of about 80 bytes and is in the page cache.

## Sources

- [`open`](https://docs.python.org/3.15/builtins/functions.html#open), [`mmap`](https://docs.python.org/3.15/library/mmap.html)
- [PEP 686, Make UTF-8 mode default](https://peps.python.org/pep-0686/)
