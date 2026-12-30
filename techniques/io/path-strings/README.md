# Build thousands of paths as strings

`pathlib` creates an object for each step of a path. Building 1,000 paths with `str(base / "users" / name)` took 2.5 ms, `os.path.join` was 8.99× faster, and an f-string with the folder worked out beforehand 72.0× faster.

```python
folder = str(base / "users")  # pathlib once
paths = [f"{folder}/{name}" for name in names]  # strings in the loop
```

## Use it when

- A loop makes tens of thousands of paths and does little else with them, for example to look them up in a set.

## Don't use it when

- You open the file. That takes longer than building the `Path`, and `pathlib` is clearer.
- The parts come from users, or may be absolute or contain `..`. An f-string checks nothing.
- The code runs on Windows and shows the paths to people. Use `os.path.join`, which puts in the right separator.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `str(base / 'users' / name)` | 2.5 ms ±1% | baseline |
| default | `os.path.join(base, 'users', name)` | 278 µs ±2% | 8.99× faster |
| default | `f"{folder}/{name}"` | 34.8 µs ±1% | 72.00× faster |
| default + JIT | `str(base / 'users' / name)` | 2.22 ms ±1% | baseline |
| default + JIT | `os.path.join(base, 'users', name)` | 223 µs ±7% | 9.97× faster |
| default + JIT | `f"{folder}/{name}"` | 32 µs ±4% | 69.49× faster |
| free-threaded | `str(base / 'users' / name)` | 2.66 ms ±1% | baseline |
| free-threaded | `os.path.join(base, 'users', name)` | 286 µs ±3% | 9.30× faster |
| free-threaded | `f"{folder}/{name}"` | 38.4 µs ±2% | 69.23× faster |

## Sources

- [`pathlib`](https://docs.python.org/3.15/library/pathlib.html)
- [`os.path.join`](https://docs.python.org/3.15/library/os.path.html#os.path.join)
