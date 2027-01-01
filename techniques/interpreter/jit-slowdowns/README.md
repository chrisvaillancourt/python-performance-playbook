# Why the JIT slows some programs down

The JIT is made for small hot loops, and loses on a large amount of hot code. The same 6,000 calls took 2.34× as long with the JIT as without it when they were spread over 300 copies of one function, and 1.51× as long with 100 copies. With a single copy, the JIT was 1.30× faster.

A second loss is smaller and more specific. Reading `d[key]` was 1.23× slower with the JIT, and writing it 1.46× slower.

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.10GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings. 3 of 20 timings vary by more than 10%.

| Case | Variant | default | default + JIT |
|---|---|---|---|
| the same work in more functions | `1 hot function` | 1.73 ms ±6%, baseline | 1.33 ms ±1%, 1.30× faster |
| the same work in more functions | `10 hot functions` | 1.78 ms ±0%, baseline | 1.55 ms ±4%, 1.15× faster |
| the same work in more functions | `30 hot functions` | 1.78 ms ±0%, baseline | 1.88 ms ±3%, 1.05× slower |
| the same work in more functions | `100 hot functions` | 1.78 ms ±1%, baseline | 2.7 ms ±3%, 1.51× slower |
| the same work in more functions | `300 hot functions` | 1.79 ms ±1%, baseline | 4.19 ms ±3%, 2.34× slower |
| 2,000 dict and list operations | `total += d[key]` | 41.6 µs ±1%, baseline | 51.1 µs ±1%, 1.23× slower |
| 2,000 dict and list operations | `total += d.get(key)` | 51.4 µs ±3%, baseline | 43.4 µs ±24%, within noise |
| 2,000 dict and list operations | `if key in d` | 41.6 µs ±1%, baseline | 28 µs ±1%, 1.49× faster |
| 2,000 dict and list operations | `d[key] = value` | 28.3 µs ±3%, baseline | 41.2 µs ±7%, 1.46× slower |
| 2,000 dict and list operations | `total += list[i]` | 31.1 µs ±11%, baseline | 24.6 µs ±19%, within noise |

Every column is compared with the default build, after a warm-up. The rows of the first case do the same 6,000 calls, from 300 places in the program. The checks mentioned above were single runs and aren't part of the benchmark.

With the JIT, the first case varies from run to run. Three earlier runs, one of them with an older version of this benchmark, gave 1.90× to 2.19× for 300 copies. For 100 copies they gave 1.30×, 1.63× and no clear difference. For a single copy the JIT was 1.40× and 1.51× faster, and once the difference was within noise. In those runs, reading `d[key]` was 1.23× and 1.33× slower, and once within noise. Writing it was 1.29× slower.

## Sources

- [The JIT, in the CPython source](https://github.com/python/cpython/blob/3.15/InternalDocs/jit.md), on traces and executors
- [`Python/jit.c`](https://github.com/python/cpython/blob/3.15/Python/jit.c), where each executor gets its own memory pages
