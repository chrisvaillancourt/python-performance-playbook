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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 36 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| contains, 1,000 lines | `pattern.search(line)` | 87 µs ±1%, baseline | 89.1 µs ±19%, baseline | 83.3 µs ±1%, baseline |
| contains, 1,000 lines | `"status=500" in line` | 34.5 µs ±2%, 2.52× faster | 30.7 µs ±4%, 2.90× faster | 39.1 µs ±17%, 2.13× faster |
| starts with | `pattern.prefixmatch(line)` | 94.8 µs ±2%, baseline | 89.7 µs ±1%, baseline | 71.3 µs ±2%, baseline |
| starts with | `line.startswith("2026-")` | 23.8 µs ±9%, 3.99× faster | 17.3 µs ±2%, 5.19× faster | 25.6 µs ±0%, 2.78× faster |
| extract a field | `pattern.search(line)` | 165 µs ±1%, baseline | 146 µs ±1%, baseline | 142 µs ±7%, baseline |
| extract a field | `re.search(text, line)` | 321 µs ±3%, 1.94× slower | 286 µs ±1%, 1.96× slower | 301 µs ±1%, 2.12× slower |
| extract a field | `line.partition() twice` | 132 µs ±2%, 1.26× faster | 114 µs ±2%, 1.27× faster | 135 µs ±1%, within noise |
| extract a field | `pattern.findall(all_lines)` | 97 µs ±1%, 1.70× faster | 96.4 µs ±1%, 1.51× faster | 90.9 µs ±1%, 1.56× faster |
| contains, one text of 73 KB | `compile("CRITICAL").search(text)` | 19.4 µs ±0%, baseline | 19.4 µs ±1%, baseline | 19.3 µs ±0%, baseline |
| contains, one text of 73 KB | `"CRITICAL" in text` | 29.2 µs ±1%, 1.51× slower | 29.2 µs ±1%, 1.51× slower | 29.1 µs ±0%, 1.51× slower |
| the same, another word | `compile("status=503").search(text)` | 43.7 µs ±10%, baseline | 44.3 µs ±13%, baseline | 41.2 µs ±1%, baseline |
| the same, another word | `"status=503" in text` | 35.6 µs ±1%, 1.23× faster | 35.4 µs ±0%, 1.25× faster | 35.5 µs ±1%, 1.16× faster |

One in ten of the 1,000 lines has no date and no status.

## Sources

- [`str.partition`](https://docs.python.org/3.15/builtins/stdtypes.html#str.partition)
- [`re.compile`](https://docs.python.org/3.15/library/re.html#re.compile), [`re.prefixmatch`](https://docs.python.org/3.15/library/re.html#re.prefixmatch)
