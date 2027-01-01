# Write a file in few calls

Each call to `file.write` or `print` costs time, even though the file has a buffer. Joining the lines and writing once was 2.24× faster than calling `write` for each of 20,000 lines. `writelines` with a generator was no faster than the loop. Compared with `write`, `print(line, file=file)` was 1.64× slower. With `flush=True` it was 7.44× slower, because every line then goes to the operating system by itself.

```python
with open(path, "w") as file:
    if lines:  # without lines, join would leave one empty line
        file.write("\n".join(lines) + "\n")

with open(path, "w") as file:  # too much for one string
    for batch in batched(lines, 10_000):
        file.write("\n".join(batch) + "\n")
```

## Use it when

- You write many short lines, to a file or to standard output.

## Don't use it when

- Someone watches the output as it appears, or a crash must not lose the last lines. Then `flush=True` is the point.
- The lines are made one at a time over a long run. Write each one and let the buffer collect them.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `file.write(line) in a loop` | 1.53 ms ±4% | baseline |
| default | `print(line, file=file)` | 2.51 ms ±2% | 1.64× slower |
| default | `print(line, file=file, flush=True)` | 11.4 ms ±7% | 7.44× slower |
| default | `file.writelines(...)` | 1.67 ms ±4% | 1.10× slower |
| default | `file.write("\n".join(lines))` | 683 µs ±6% | 2.24× faster |
| default + JIT | `file.write(line) in a loop` | 1.47 ms ±3% | baseline |
| default + JIT | `print(line, file=file)` | 2.42 ms ±5% | 1.64× slower |
| default + JIT | `print(line, file=file, flush=True)` | 11 ms ±1% | 7.49× slower |
| default + JIT | `file.writelines(...)` | 1.78 ms ±10% | 1.21× slower |
| default + JIT | `file.write("\n".join(lines))` | 674 µs ±6% | 2.18× faster |
| free-threaded | `file.write(line) in a loop` | 1.83 ms ±6% | baseline |
| free-threaded | `print(line, file=file)` | 3.17 ms ±7% | 1.73× slower |
| free-threaded | `print(line, file=file, flush=True)` | 12.1 ms ±2% | 6.60× slower |
| free-threaded | `file.writelines(...)` | 2.16 ms ±5% | 1.19× slower |
| free-threaded | `file.write("\n".join(lines))` | 615 µs ±8% | 2.97× faster |

## Sources

- [`io.TextIOBase.write`](https://docs.python.org/3.15/library/io.html#io.TextIOBase.write)
- [`print`](https://docs.python.org/3.15/builtins/functions.html#print)
