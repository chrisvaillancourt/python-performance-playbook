# Upgrade from 3.14 for the standard library, not for the interpreter

Python 3.15 runs plain Python code at nearly the speed of 3.14 (see [choosing a build](../choose-a-build/README.md)), but several standard library functions became much faster. Compared with 3.14 on the same machine:

- `binascii.hexlify` and `bytes.hex` of 64 KiB: @@ratio: binascii.hexlify@@ and @@ratio: bytes.hex@@ faster
- `date.today()`: @@ratio: date.today()@@
- `csv.Sniffer().sniff()`: @@ratio: csv.Sniffer().sniff(text)@@
- `json.dumps` of strings that need no escaping: @@ratio: json.dumps(list of strings)@@. With one quote in each string it was @@ratio or "no difference": json.dumps(strings with a quote)@@. Line breaks and, by default, letters like `é` need escaping too. A list of small dicts gained @@ratio: json.dumps(records)@@.
- `bytes.translate` without deletions: @@ratio: bytes.translate(table)@@
- calling a `functools.partial` with keyword arguments: @@ratio: partial(f, key=...)(key=...)@@

[Base 64, base 32 and base 85](../../bytes/text-encodings/README.md) gained the most.

Some announced gains didn't show up. The changelog says that sorting randomly ordered lists is often a bit faster and that going through the lines of a `BufferedReader` is about 49% faster. Neither was the case here. Digests of 32 bytes from `hash.hexdigest()` were level too.

## Use it when

- You decide whether an upgrade is worth it for speed. Look for these functions in a profile of your program.
- You keep a workaround or a dependency because one of them was slow. Measure again.

## Don't use it when

- Your program spends its time in your own Python code. The upgrade changes little there.
- You expect the ratios from the release notes. They depend on the size and content of the input: the notes give 1.6× for `csv.Sniffer`, and up to 2.2× for strings in `json`.

## Results

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `json.dumps(list of strings)` | 105 µs ±2%, baseline | 58 µs ±2%, 1.81× faster | 59.3 µs ±0%, 1.77× faster |
| `json.loads(list of strings)` | 60 µs ±1%, baseline | 57.7 µs ±2%, 1.04× faster | 62.6 µs ±2%, 1.04× slower |
| `copy.deepcopy(records)` | 202 µs ±3%, baseline | 188 µs ±1%, 1.07× faster | 203 µs ±1%, within noise |
| `sorted(random integers)` | 979 µs ±1%, baseline | 987 µs ±1%, within noise | 980 µs ±1%, within noise |
| `hash.hexdigest()` | 137 ns ±2%, baseline | 132 ns ±2%, within noise | 139 ns ±2%, within noise |
| `binascii.hexlify(64 KiB)` | 29.9 µs ±5%, baseline | 5.04 µs ±2%, 5.93× faster | 5.3 µs ±2%, 5.64× faster |
| `bytes.translate(table)` | 16.8 µs ±2%, baseline | 12 µs ±2%, 1.39× faster | 12.6 µs ±3%, 1.33× faster |
| `for line in binary file` | 286 µs ±3%, baseline | 302 µs ±2%, 1.05× slower | 364 µs ±2%, 1.27× slower |
| `RawIOBase.readall()` | 38.4 µs ±4%, baseline | 31.7 µs ±4%, 1.21× faster | 15.4 µs ±2%, 2.49× faster |
| `date.today()` | 380 ns ±2%, baseline | 82.2 ns ±3%, 4.62× faster | 88.6 ns ±2%, 4.29× faster |
| `partial(f, key=...)(key=...)` | 144 ns ±3%, baseline | 113 ns ±2%, 1.27× faster | 151 ns ±1%, 1.05× slower |
| `csv.Sniffer().sniff(text)` | 2.56 ms ±2%, baseline | 691 µs ±2%, 3.70× faster | 787 µs ±2%, 3.25× faster |

Every variant is compared with itself on 3.14.

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [Python 3.15 changelog](https://docs.python.org/3.15/whatsnew/changelog.html)
