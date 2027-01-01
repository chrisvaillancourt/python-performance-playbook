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

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 34 of 42 timings vary by more than 10%.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `json.dumps(list of strings)` | 123 µs ±20%, baseline | 66.7 µs ±9%, 1.85× faster | 67.2 µs ±12%, 1.84× faster |
| `json.dumps(strings with a quote)` | 140 µs ±24%, baseline | 105 µs ±18%, within noise | 90 µs ±1%, 1.55× faster |
| `json.dumps(records)` | 124 µs ±19%, baseline | 101 µs ±18%, within noise | 93.6 µs ±8%, within noise |
| `json.loads(list of strings)` | 76.8 µs ±19%, baseline | 67.9 µs ±19%, within noise | 73.1 µs ±16%, within noise |
| `copy.deepcopy(records)` | 313 µs ±21%, baseline | 244 µs ±24%, within noise | 235 µs ±22%, within noise |
| `sorted(random integers)` | 1.18 ms ±12%, baseline | 1.17 ms ±12%, within noise | 1.12 ms ±14%, within noise |
| `hash.hexdigest()` | 184 ns ±23%, baseline | 154 ns ±14%, within noise | 156 ns ±14%, within noise |
| `binascii.hexlify(64 KiB)` | 43.2 µs ±27%, baseline | 5.37 µs ±4%, 8.03× faster | 5.6 µs ±5%, 7.71× faster |
| `bytes.hex(64 KiB)` | 51.7 µs ±27%, baseline | 5.97 µs ±19%, 8.66× faster | 5.42 µs ±1%, 9.53× faster |
| `bytes.translate(table)` | 20.8 µs ±19%, baseline | 13 µs ±8%, 1.59× faster | 16.4 µs ±24%, within noise |
| `for line in binary file` | 333 µs ±11%, baseline | 357 µs ±15%, within noise | 428 µs ±17%, within noise |
| `date.today()` | 541 ns ±22%, baseline | 107 ns ±26%, 5.04× faster | 105 ns ±26%, 5.17× faster |
| `partial(f, key=...)(key=...)` | 178 ns ±23%, baseline | 154 ns ±19%, within noise | 164 ns ±4%, within noise |
| `csv.Sniffer().sniff(text)` | 3.06 ms ±21%, baseline | 829 µs ±15%, 3.69× faster | 878 µs ±16%, 3.48× faster |

Every variant is compared with itself on 3.14.

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [Python 3.15 changelog](https://docs.python.org/3.15/whatsnew/changelog.html)
