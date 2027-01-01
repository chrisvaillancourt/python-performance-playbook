# Use string methods before regular expressions

On log lines of up to 90 characters, `in` was @@ratio: in against pattern.search, contains, 1,000 lines@@ than a compiled pattern, `startswith` @@ratio: startswith against prefixmatch@@, and cutting out one field with `partition` @@ratio: partition against pattern.search, extract a field@@. In one long text there is less to gain: looking for two words in 73 KB took `in` @@time: in, one text, CRITICAL@@ and @@time: in, one text, status=503@@, and a pattern @@time: pattern, one text, CRITICAL@@ and @@time: pattern, one text, status=503@@.

When you do need a pattern, two things help. Compile it once: `re.search(text, line)` was @@ratio: re.search against pattern.search@@ than a compiled pattern even though `re` caches it. And run it over the whole text instead of line by line: `findall` was @@ratio: findall against pattern.search@@.

```python
failed = [line for line in lines if "status=500" in line]
dated = [line for line in lines if line.startswith(("2026-", "2027-"))]  # several at once
value = line.partition("status=")[2].partition(" ")[0]  # "" if the field is missing
name = path.removeprefix("/api/")

STATUS = re.compile(r"status=(\d+)")  # at module level
codes = STATUS.findall(log_text)  # one call, not one for each line
```

Python 3.15 adds `pattern.prefixmatch()`, a clearer name for `match()`.

## Use it when

- The text you look for is fixed, or the format has simple separators.

## Don't use it when

- You would need several string calls to replace one pattern. Each one costs something too.
- The input can vary in ways that only the pattern handles, such as optional spaces. `partition` takes everything up to the next space, even if it isn't a number.
- `findall`: you need to know which line a match came from, or the pattern has `\s` or `[^...]`, which run on into the next line. `user=\s*(\w+)` finds a wrong value after an empty `user=`. `^` and `$` need `re.MULTILINE`.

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

One in ten of the 1,000 lines has no date and no status.

## Sources

- [`str.partition`](https://docs.python.org/3.15/builtins/stdtypes.html#str.partition)
- [`re.compile`](https://docs.python.org/3.15/library/re.html#re.compile), [`re.prefixmatch`](https://docs.python.org/3.15/library/re.html#re.prefixmatch)
