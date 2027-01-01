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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| count files in a folder | `Path.iterdir(), is_file()` | 142 µs ±2%, baseline | 131 µs ±1%, baseline | 142 µs ±1%, baseline |
| count files in a folder | `os.listdir(), isfile()` | 108 µs ±2%, 1.31× faster | 98 µs ±1%, 1.34× faster | 101 µs ±1%, 1.40× faster |
| count files in a folder | `os.scandir(), is_file()` | 22.4 µs ±2%, 6.32× faster | 22.3 µs ±2%, 5.90× faster | 22.4 µs ±2%, 6.32× faster |
| add up file sizes | `Path.iterdir(), stat()` | 135 µs ±1%, baseline | 128 µs ±1%, baseline | 140 µs ±7%, baseline |
| add up file sizes | `os.scandir(), stat()` | 78 µs ±2%, 1.73× faster | 75.6 µs ±2%, 1.70× faster | 73.9 µs ±2%, 1.90× faster |
| find *.txt in a tree | `Path.rglob()` | 2.05 ms ±1%, baseline | 1.96 ms ±2%, baseline | 2.1 ms ±2%, baseline |
| find *.txt in a tree | `Path.walk()` | 581 µs ±2%, 3.52× faster | 522 µs ±1%, 3.75× faster | 602 µs ±1%, 3.49× faster |
| find *.txt in a tree | `os.walk()` | 546 µs ±1%, 3.75× faster | 502 µs ±1%, 3.90× faster | 585 µs ±2%, 3.59× faster |

Each folder holds 100 small files, on a local disk with everything cached.

## Sources

- [`os.scandir`](https://docs.python.org/3.15/library/os.html#os.scandir), [`os.walk`](https://docs.python.org/3.15/library/os.html#os.walk)
- [`pathlib.Path.walk`](https://docs.python.org/3.15/library/pathlib.html#pathlib.Path.walk)
