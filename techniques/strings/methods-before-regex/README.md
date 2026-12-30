# Use string methods before regular expressions

`in` was 2.34× faster than a compiled pattern for finding fixed text, and `startswith` 4.17× faster than matching at the start. Cutting out one field with `partition` was 1.32× faster than `pattern.search`.

When you do need a pattern, two things help. Compile it once: `re.search(text, line)` was 1.98× slower than a compiled pattern even though `re` caches it. And run it over the whole text instead of line by line: `findall` was 1.66× faster.

```python
failed = [line for line in lines if "status=500" in line]
gets = [line for line in lines if line.startswith(("GET ", "HEAD "))]  # several at once
value = line.partition("status=")[2].partition(" ")[0]
name = path.removeprefix("/api/")

STATUS = re.compile(r"status=(\d+)")  # at module level
codes = STATUS.findall(log_text)  # one call, not one for each line
```

Python 3.15 adds `pattern.prefixmatch()`, a clearer name for `match()`. They do the same at the same speed.

## Use it when

- The text you look for is fixed, or the format has simple separators.

## Don't use it when

- You would need several string calls to replace one pattern. Measure first, because each call costs something too.
- The input can vary in ways that only the pattern handles, such as optional spaces.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| contains | `pattern.search(line)` | 74.1 µs ±2%, baseline | 70.8 µs ±2%, baseline | 73.3 µs ±1%, baseline |
| contains | `"status=" in line` | 31.6 µs ±2%, 2.34× faster | 28.4 µs ±2%, 2.50× faster | 33.7 µs ±1%, 2.17× faster |
| starts with | `pattern.prefixmatch(line)` | 89.3 µs ±2%, baseline | 88.4 µs ±1%, baseline | 70.3 µs ±6%, baseline |
| starts with | `line.startswith("2026-")` | 21.4 µs ±9%, 4.17× faster | 16.9 µs ±1%, 5.22× faster | 24.3 µs ±2%, 2.89× faster |
| extract a field | `pattern.search(line)` | 151 µs ±1%, baseline | 141 µs ±1%, baseline | 135 µs ±1%, baseline |
| extract a field | `re.search(text, line)` | 300 µs ±1%, 1.98× slower | 279 µs ±2%, 1.98× slower | 289 µs ±0%, 2.14× slower |
| extract a field | `line.partition() twice` | 115 µs ±3%, 1.32× faster | 99 µs ±3%, 1.42× faster | 120 µs ±2%, 1.12× faster |
| extract a field | `pattern.findall(all_lines)` | 91.4 µs ±4%, 1.66× faster | 89.1 µs ±1%, 1.58× faster | 85.2 µs ±6%, 1.58× faster |

Each run handles 1,000 log lines of about 80 characters.

## Sources

- [`str.partition`](https://docs.python.org/3.15/builtins/stdtypes.html#str.partition)
- [`re.compile`](https://docs.python.org/3.15/library/re.html#re.compile), [`re.prefixmatch`](https://docs.python.org/3.15/library/re.html#re.prefixmatch)
