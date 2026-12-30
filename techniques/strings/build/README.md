# Build strings with `join`, and never with `+=` on an attribute

Collecting the pieces in a list and joining them was 2.12× faster than `text += piece` for 1,000 pieces on the default build, and level with it on the free-threaded one. So the old advice still holds. The usual reason for it doesn't: `+=` on a local variable no longer copies the whole text each time, because CPython extends the string in place while nothing else refers to it. Its cost for each piece stayed the same with ten times as many pieces.

The real danger is `self.text += piece`. An attribute doesn't get that treatment, so every step copies everything. It was 2.81× slower than a local variable with 1,000 pieces and 36.5× slower with 10,000.

```python
text = "".join(pieces)  # when the pieces are in a list already

parts = []  # when a loop makes them
for row in rows:
    parts.append(render(row))
text = "".join(parts)
```

## Use it when

- A loop puts together more than a handful of pieces.
- The text is kept on an object, or in a dict or list, while it grows. Keep a list of parts there and join it when someone asks for the text.
- The pieces are in a list or tuple already. `"".join(pieces)` was 10.2× faster than the loop.

## Don't use it when

- You combine a few values. [An f-string](../formatting/README.md) is faster and easier to read.
- You write to a file. Write the pieces, without building one string first.
- Working code uses `+=` on a short local string outside a hot path. It isn't a trap any more.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 1,000 pieces | `text += piece` | 28.4 µs ±1%, baseline | 25.7 µs ±1%, baseline | 23.1 µs ±1%, baseline |
| 1,000 pieces | `self.text += piece` | 79.7 µs ±1%, 2.81× slower | 73.4 µs ±1%, 2.86× slower | 65 µs ±2%, 2.81× slower |
| 1,000 pieces | `parts.append(), "".join(parts)` | 13.4 µs ±1%, 2.12× faster | 9.15 µs ±1%, 2.80× faster | 24.2 µs ±1%, 1.05× slower |
| 1,000 pieces | `"".join(pieces), already a list` | 2.79 µs ±1%, 10.18× faster | 2.87 µs ±12%, 8.95× faster | 2.96 µs ±2%, 7.83× faster |
| 10,000 pieces | `text += piece` | 292 µs ±1%, baseline | 263 µs ±1%, baseline | 253 µs ±1%, baseline |
| 10,000 pieces | `self.text += piece` | 10.6 ms ±2%, 36.49× slower | 10.8 ms ±2%, 40.99× slower | 11.2 ms ±1%, 44.35× slower |
| 10,000 pieces | `parts.append(), "".join(parts)` | 129 µs ±0%, 2.25× faster | 87.7 µs ±1%, 3.00× faster | 259 µs ±1%, within noise |
| 10,000 pieces | `"".join(pieces), already a list` | 28.6 µs ±13%, 10.21× faster | 27.7 µs ±2%, 9.52× faster | 29.5 µs ±1%, 8.59× faster |

## Sources

- [`str.join`](https://docs.python.org/3.15/builtins/stdtypes.html#str.join)
- [Common Sequence Operations: note 6 on concatenation](https://docs.python.org/3.15/builtins/stdtypes.html#common-sequence-operations)
