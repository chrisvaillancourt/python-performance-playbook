# List folders with `os.scandir`, and trees with `walk`

`os.scandir` returns entries that already know whether they are files or folders, because the operating system says so in the listing. Listing the files of a folder was @@ratio: list the files, os.scandir, is_file@@ faster than with `Path.iterdir()` and `is_file()`, which ask again for every file. If you want `Path` objects, change one word: `path.info.is_file()` (3.14) uses the listing too, and was @@ratio: list the files, info.is_file@@ faster.

```python
with os.scandir(folder) as entries:
    files = [entry.path for entry in entries if entry.is_file()]

files = [path for path in folder.iterdir() if path.info.is_file()]

for folder, subfolders, names in os.walk(root):
    subfolders[:] = [name for name in subfolders if name != ".git"]  # don't go in there
    matches = [os.path.join(folder, name) for name in names if name.endswith(".txt")]
```

To find files by name in a tree, `os.walk` was @@ratio: every file matches, os.walk with os.path.join@@ faster than `Path.rglob` when every file matched, and @@ratio: 1 file in 20 matches, os.walk with os.path.join@@ when one in 20 did. `Path.walk()` (3.12) gives the folder as a `Path`, and was @@ratio: every file matches, Path.walk@@ and @@ratio: 1 file in 20 matches, Path.walk@@ faster.

## Use it when

- Folders hold hundreds of files or more, or the files are on a network drive, where each question takes a round trip.
- Whole subtrees can be skipped. `rglob` can't do that.

## Don't use it when

- The folder is small. `Path.iterdir()` and `Path.rglob()` are easier to read.
- You also want folders whose name matches. `rglob` returns them, and `names` holds only files.
- The files may change while you work. An entry and `path.info` keep their first answer.
- You need the size or the time of each file. On Linux `entry.stat()` still asks the system once for each file, so the gain is smaller (@@ratio: add up file sizes, os.scandir@@). On Windows it is free.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 1 of 45 timings varies by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| list the files of a folder | `Path.iterdir(), is_file()` | 147 µs ±2%, baseline | 135 µs ±2%, baseline | 149 µs ±2%, baseline |
| list the files of a folder | `Path.iterdir(), info.is_file()` | 68 µs ±2%, 2.16× faster | 63.6 µs ±2%, 2.12× faster | 74.6 µs ±2%, 1.99× faster |
| list the files of a folder | `os.listdir(), isfile()` | 104 µs ±2%, 1.41× faster | 93.6 µs ±2%, 1.44× faster | 105 µs ±2%, 1.42× faster |
| list the files of a folder | `os.scandir(), is_file()` | 23.1 µs ±2%, 6.37× faster | 22.3 µs ±2%, 6.04× faster | 22.7 µs ±2%, 6.56× faster |
| list the files of a folder | `os.scandir(), is_file(), Path()` | 50 µs ±2%, 2.94× faster | 47.4 µs ±2%, 2.85× faster | 50.9 µs ±2%, 2.92× faster |
| add up file sizes | `Path.iterdir(), stat()` | 137 µs ±2%, baseline | 134 µs ±2%, baseline | 138 µs ±2%, baseline |
| add up file sizes | `os.scandir(), stat()` | 78.7 µs ±2%, 1.75× faster | 77.7 µs ±2%, 1.73× faster | 77 µs ±2%, 1.79× faster |
| find *.txt, every file matches | `Path.rglob()` | 2.23 ms ±3%, baseline | 2.12 ms ±3%, baseline | 2.14 ms ±3%, baseline |
| find *.txt, every file matches | `Path.walk(), folder / name` | 1.42 ms ±3%, 1.57× faster | 1.27 ms ±8%, 1.67× faster | 1.43 ms ±10%, 1.49× faster |
| find *.txt, every file matches | `os.walk(), os.path.join()` | 979 µs ±2%, 2.27× faster | 830 µs ±2%, 2.56× faster | 979 µs ±2%, 2.19× faster |
| find *.txt, every file matches | `os.walk(), f-string` | 629 µs ±2%, 3.54× faster | 596 µs ±8%, 3.56× faster | 645 µs ±2%, 3.32× faster |
| find *.txt, 1 file in 20 matches | `Path.rglob()` | 1.34 ms ±2%, baseline | 1.31 ms ±2%, baseline | 1.38 ms ±2%, baseline |
| find *.txt, 1 file in 20 matches | `Path.walk(), folder / name` | 616 µs ±2%, 2.18× faster | 573 µs ±2%, 2.29× faster | 659 µs ±2%, 2.10× faster |
| find *.txt, 1 file in 20 matches | `os.walk(), os.path.join()` | 579 µs ±3%, 2.32× faster | 539 µs ±2%, 2.43× faster | 614 µs ±1%, 2.25× faster |
| find *.txt, 1 file in 20 matches | `os.walk(), f-string` | 551 µs ±1%, 2.43× faster | 526 µs ±2%, 2.49× faster | 590 µs ±2%, 2.34× faster |

Each folder holds 100 small files, on a local disk with everything cached.

## Sources

- [`os.scandir`](https://docs.python.org/3.15/library/os.html#os.scandir), [`os.walk`](https://docs.python.org/3.15/library/os.html#os.walk)
- [`pathlib.Path.walk`](https://docs.python.org/3.15/library/pathlib.html#pathlib.Path.walk)
