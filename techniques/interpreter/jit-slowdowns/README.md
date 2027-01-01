# Why the JIT slows some programs down

The JIT is made for small hot loops, and loses on a large amount of hot code. The same 6,000 calls took 2.19× as long with the JIT as without it when they were spread over 300 copies of one function, and 1.63× as long with 100 copies. With a single copy, the JIT was faster in two of three runs.

A second loss is smaller and more specific. Reading `d[key]` was 1.23× slower with the JIT, and writing it 1.29× slower.

**Much hot code.** The calls are the same in every row of the first case. Each place in the program always calls the same copy, with the same type, so this isn't about mixed types or bad specialization. What differs is the number of places in memory that hold the hot code. The interpreter runs every function with its own machine code, once for all of them. The JIT writes a new piece for every hot loop and function.

A check points to the cache for instructions. The JIT starts each piece at the beginning of a memory page, so the pieces compete for the same few lines of that cache. [A preloaded library](places_in_memory.py) that spread the starts brought 100 copies from 325 ns to 250 ns a call, as fast as without the JIT, and 300 copies from 497 ns to 420 ns. Putting the code into huge pages changed nothing. In real programs the same trick gained 6% at most, so their loss has other causes as well, which aren't known here.

**`d[key]`.** Of about fifty operations in [a first test](operations.py), reading and writing `d[key]` were the only common ones that clearly got slower with the JIT. That holds for a dict in a local variable. With a global one, the same loop got faster. `d.get(key)`, `key in d` and `items[i]` got faster. In networkx's `betweenness_centrality`, which has many such lookups, [replacing the reads with `.get()`](networkx_get.py) took the time with the JIT from 4.22 ms to 3.78 ms. The default build needed 3.51 ms. Why `d[key]` is slower isn't known either.

You can see much hot code from outside, because the JIT keeps it in executable memory that belongs to no file. On Linux:

```python
def jit_memory(pid="self"):
    """Return the bytes of executable memory that the JIT holds in a process."""
    size = 0
    for line in open(f"/proc/{pid}/maps"):
        addresses, permissions, *_, last = line.split()
        if permissions == "r-xp" and (last == "0" or "jit" in last):
            start, _, end = addresses.partition("-")
            size += int(end, 16) - int(start, 16)
    return size
```

It counts whole pages, and the JIT puts some data behind each piece of code. [Real programs](../jit-real-programs/README.md) shows this number next to the speed of fourteen libraries.

## Use it when

- The JIT made your program slower, or helped less than you hoped, and you want to know why.
- You decide whether the JIT is worth a test. A profile with a few functions at the top is a good sign, and a flat one a bad sign, with exceptions in both directions.

## Don't use it when

- You think of merging functions or writing `.get()` to please the JIT. Leaving the JIT off is easier, and `.get()` is slower than `d[key]` without it.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT |
|---|---|---|---|
| the same work in more functions | `1 hot function` | 1.57 ms ±13%, baseline | 1.44 ms ±27%, within noise |
| the same work in more functions | `10 hot functions` | 1.76 ms ±29%, baseline | 1.92 ms ±18%, within noise |
| the same work in more functions | `30 hot functions` | 1.51 ms ±2%, baseline | 1.86 ms ±21%, within noise |
| the same work in more functions | `100 hot functions` | 1.53 ms ±2%, baseline | 2.49 ms ±21%, 1.63× slower |
| the same work in more functions | `300 hot functions` | 1.55 ms ±5%, baseline | 3.38 ms ±20%, 2.19× slower |
| 2,000 dict and list operations | `total += d[key]` | 35.9 µs ±6%, baseline | 44.2 µs ±10%, 1.23× slower |
| 2,000 dict and list operations | `total += d.get(key)` | 50.1 µs ±11%, baseline | 33.9 µs ±3%, 1.48× faster |
| 2,000 dict and list operations | `if key in d` | 39.5 µs ±10%, baseline | 25.5 µs ±24%, 1.55× faster |
| 2,000 dict and list operations | `d[key] = value` | 26.5 µs ±6%, baseline | 34.2 µs ±4%, 1.29× slower |
| 2,000 dict and list operations | `total += list[i]` | 35.9 µs ±15%, baseline | 19.3 µs ±3%, 1.86× faster |

Every column is compared with the default build, after a warm-up. The rows of the first case do the same 6,000 calls, from 300 places in the program. The checks mentioned above were single runs and aren't part of the benchmark.

With the JIT, the first case varies a lot from run to run. Two other runs, one of them with an earlier version of this benchmark, gave 2.06× and 1.90× for 300 copies. For 100 copies they gave 1.30× and no clear difference, and for a single one the JIT was 1.40× and 1.51× faster. In those runs, reading `d[key]` was 1.33× slower, and once within noise.

## Sources

- [The JIT, in the CPython source](https://github.com/python/cpython/blob/3.15/InternalDocs/jit.md), on traces and executors
- [`Python/jit.c`](https://github.com/python/cpython/blob/3.15/Python/jit.c), where each executor gets its own memory pages
