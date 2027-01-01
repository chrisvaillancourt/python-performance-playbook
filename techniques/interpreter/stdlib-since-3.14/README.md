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
| `json.dumps(list of strings)` | 121 µs ±19%, baseline | 67.2 µs ±23%, 1.80× faster | 72 µs ±18%, 1.68× faster |
| `json.dumps(strings with a quote)` | 98.4 µs ±26%, baseline | 86.2 µs ±6%, within noise | 121 µs ±28%, within noise |
| `json.dumps(records)` | 120 µs ±22%, baseline | 82.8 µs ±19%, within noise | 97.2 µs ±6%, within noise |
| `json.loads(list of strings)` | 81.6 µs ±20%, baseline | 62.8 µs ±17%, within noise | 76.8 µs ±17%, within noise |
| `copy.deepcopy(records)` | 242 µs ±23%, baseline | 228 µs ±27%, within noise | 285 µs ±28%, within noise |
| `sorted(random integers)` | 1.04 ms ±6%, baseline | 1.04 ms ±8%, within noise | 1.23 ms ±12%, within noise |
| `hash.hexdigest()` | 150 ns ±15%, baseline | 144 ns ±13%, within noise | 187 ns ±21%, within noise |
| `binascii.hexlify(64 KiB)` | 32.1 µs ±13%, baseline | 5.55 µs ±16%, 5.80× faster | 5.8 µs ±9%, 5.54× faster |
| `bytes.hex(64 KiB)` | 38.5 µs ±30%, baseline | 5.59 µs ±25%, 6.89× faster | 7.47 µs ±31%, 5.16× faster |
| `bytes.translate(table)` | 22 µs ±29%, baseline | 13 µs ±13%, 1.69× faster | 17.9 µs ±30%, within noise |
| `for line in binary file` | 315 µs ±17%, baseline | 360 µs ±25%, within noise | 520 µs ±19%, 1.65× slower |
| `date.today()` | 413 ns ±16%, baseline | 81.6 ns ±2%, 5.06× faster | 111 ns ±30%, 3.72× faster |
| `partial(f, key=...)(key=...)` | 155 ns ±14%, baseline | 129 ns ±9%, within noise | 188 ns ±25%, within noise |
| `csv.Sniffer().sniff(text)` | 2.63 ms ±2%, baseline | 812 µs ±17%, 3.24× faster | 954 µs ±26%, 2.76× faster |

Every variant is compared with itself on 3.14.

## Sources

- [What's New in Python 3.15: optimizations](https://docs.python.org/3.15/whatsnew/3.15.html#optimizations)
- [Python 3.15 changelog](https://docs.python.org/3.15/whatsnew/changelog.html)
