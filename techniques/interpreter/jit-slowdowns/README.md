# Why the JIT slows some programs down

The JIT wins on a small hot loop and loses on a large amount of hot code. One function ran 1.40× faster with it. The same work spread over 100 copies of that function ran 1.30× slower, and over 300 copies 2.06× slower. The default build took the same time for one copy or 300.

A second loss is smaller and more specific: `total += d[key]` was 1.33× slower with the JIT and `d[key] = value` 1.41× slower, while the same loop over a list was 1.46× faster.

**Much hot code.** The copies in the first case are identical, each one has its own call site, and each one sees a single type. So this isn't about mixed types or bad specialization. The interpreter runs every function with the same machine code. The JIT writes new machine code for every hot loop and function, and the processor has to fetch all of it. The code for 300 copies takes about 3 MiB, and this machine has 32 KiB of instruction cache for each core.

**`d[key]`.** Of about fifty operations in a first test, reading and writing `d[key]` were the only common ones that clearly got slower with the JIT. `d.get(key)`, `key in d` and `items[i]` got faster. In networkx's `betweenness_centrality`, which consists of such lookups, replacing the reads with `.get()` took the time with the JIT from 4.22 ms to 3.78 ms. The default build needed 3.51 ms. Why `d[key]` is slower isn't known here.

You can see the first one from outside, because the JIT keeps its code in executable memory that belongs to no file. On Linux:

```python
def jit_code_size(pid="self"):
    """Return the bytes of machine code that the JIT holds in a process."""
    size = 0
    for line in open(f"/proc/{pid}/maps"):
        addresses, permissions, *_, last = line.split()
        if permissions == "r-xp" and (last == "0" or "jit" in last):
            start, _, end = addresses.partition("-")
            size += int(end, 16) - int(start, 16)
    return size
```

[Real programs](../jit-real-programs/README.md) shows this number next to the speed of fourteen libraries.

## Use it when

- The JIT made your program slower, or helped less than you hoped, and you want to know why.
- You decide whether the JIT is worth a test. A profile with one to five functions at the top is a good sign. If it takes ten or more to add up to 80% of the time, it is a bad one.

## Don't use it when

- You think of merging functions or writing `.get()` to please the JIT. Leaving the JIT off is easier, and `.get()` is slower than `d[key]` without it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT |
|---|---|---|---|
| the same work in more functions | `1 hot function` | 1.63 ms ±0%, baseline | 1.17 ms ±1%, 1.40× faster |
| the same work in more functions | `10 hot functions` | 1.52 ms ±0%, baseline | 1.33 ms ±1%, 1.14× faster |
| the same work in more functions | `30 hot functions` | 1.51 ms ±1%, baseline | 1.5 ms ±25%, within noise |
| the same work in more functions | `100 hot functions` | 1.51 ms ±1%, baseline | 1.95 ms ±1%, 1.30× slower |
| the same work in more functions | `300 hot functions` | 1.5 ms ±0%, baseline | 3.09 ms ±6%, 2.06× slower |
| 2,000 dict and list operations | `total += d[key]` | 34.7 µs ±0%, baseline | 46.1 µs ±19%, 1.33× slower |
| 2,000 dict and list operations | `total += d.get(key)` | 43.8 µs ±0%, baseline | 34 µs ±1%, 1.29× faster |
| 2,000 dict and list operations | `if key in d` | 35 µs ±0%, baseline | 23.4 µs ±1%, 1.50× faster |
| 2,000 dict and list operations | `d[key] = value` | 24.1 µs ±0%, baseline | 34 µs ±1%, 1.41× slower |
| 2,000 dict and list operations | `total += list[i]` | 27.8 µs ±1%, baseline | 19.1 µs ±1%, 1.46× faster |

Every column is compared with the default build, after a warm-up. The rows of the first case do the same 6,000 calls.

To check the explanation for the first case, a preloaded library changed where the JIT's code lies in memory. Huge pages made no difference, so the cost isn't the lookup of memory pages. Spreading the start of each piece over the lines of the cache brought 100 copies from 325 ns to 250 ns a call, but sqlglot, markdown-it-py and pycparser gained 6% at most. This fits a full instruction cache and doesn't prove it. These were single runs by hand and aren't part of the benchmark, like the numbers for networkx above.

## Sources

- [The JIT, in the CPython source](https://github.com/python/cpython/blob/3.15/InternalDocs/jit.md), on traces and executors
- [`Python/jit.c`](https://github.com/python/cpython/blob/3.15/Python/jit.c), where each executor gets its own memory pages
