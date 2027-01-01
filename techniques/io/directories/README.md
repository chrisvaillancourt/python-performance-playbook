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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 28 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| list the files of a folder | `Path.iterdir(), is_file()` | 165 µs ±16%, baseline | 145 µs ±12%, baseline | 152 µs ±2%, baseline |
| list the files of a folder | `Path.iterdir(), info.is_file()` | 70.1 µs ±2%, 2.36× faster | 70.6 µs ±17%, 2.06× faster | 84.1 µs ±17%, 1.81× faster |
| list the files of a folder | `os.listdir(), isfile()` | 115 µs ±18%, 1.44× faster | 102 µs ±12%, 1.43× faster | 112 µs ±10%, 1.36× faster |
| list the files of a folder | `os.scandir(), is_file()` | 27.8 µs ±22%, 5.95× faster | 23.5 µs ±5%, 6.17× faster | 24.4 µs ±12%, 6.25× faster |
| list the files of a folder | `os.scandir(), is_file(), Path()` | 59.9 µs ±20%, 2.76× faster | 56.7 µs ±20%, 2.56× faster | 56.8 µs ±18%, 2.68× faster |
| add up file sizes | `Path.iterdir(), stat()` | 145 µs ±6%, baseline | 153 µs ±22%, baseline | 165 µs ±18%, baseline |
| add up file sizes | `os.scandir(), stat()` | 82.3 µs ±2%, 1.76× faster | 83.9 µs ±6%, 1.83× faster | 90.5 µs ±15%, 1.82× faster |
| find *.txt, every file matches | `Path.rglob()` | 2.48 ms ±17%, baseline | 2.37 ms ±16%, baseline | 2.28 ms ±3%, baseline |
| find *.txt, every file matches | `Path.walk(), folder / name` | 1.46 ms ±6%, 1.70× faster | 1.33 ms ±3%, 1.78× faster | 1.53 ms ±17%, 1.49× faster |
| find *.txt, every file matches | `os.walk(), os.path.join()` | 1.13 ms ±25%, 2.19× faster | 914 µs ±15%, 2.59× faster | 1.03 ms ±5%, 2.21× faster |
| find *.txt, every file matches | `os.walk(), f-string` | 695 µs ±18%, 3.57× faster | 641 µs ±14%, 3.69× faster | 679 µs ±3%, 3.35× faster |
| find *.txt, 1 file in 20 matches | `Path.rglob()` | 1.48 ms ±15%, baseline | 1.39 ms ±9%, baseline | 1.49 ms ±17%, baseline |
| find *.txt, 1 file in 20 matches | `Path.walk(), folder / name` | 645 µs ±1%, 2.30× faster | 592 µs ±3%, 2.35× faster | 685 µs ±4%, 2.17× faster |
| find *.txt, 1 file in 20 matches | `os.walk(), os.path.join()` | 613 µs ±11%, 2.42× faster | 576 µs ±11%, 2.41× faster | 730 µs ±23%, 2.04× faster |
| find *.txt, 1 file in 20 matches | `os.walk(), f-string` | 581 µs ±2%, 2.55× faster | 579 µs ±11%, 2.40× faster | 730 µs ±20%, 2.04× faster |

Each folder holds 100 small files, on a local disk with everything cached.

## Sources

- [`os.scandir`](https://docs.python.org/3.15/library/os.html#os.scandir), [`os.walk`](https://docs.python.org/3.15/library/os.html#os.walk)
- [`pathlib.Path.walk`](https://docs.python.org/3.15/library/pathlib.html#pathlib.Path.walk)
