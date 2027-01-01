# Build strings with `join`, and use `+=` only on a plain local variable

For 1,000 pieces that the loop makes itself, `"".join([...])` was @@ratio: join with a comprehension against text += f"...", make 1,000 pieces@@ than `text += piece`, and appending to a list first was @@ratio: parts.append against text += f"...", make 1,000 pieces@@. When the pieces are in a list already, joining them was @@ratio: "".join(pieces) against text += piece, 1,000 ready pieces@@.

So `+=` is not the disaster it is said to be, but only in one case: a plain local variable and the form `text += piece`. There, CPython extends the string in place as long as nothing else refers to it. Everything else copies the whole text at every step. With 10,000 pieces that made these slower than the plain local variable:

- `self.text += piece`: @@ratio: self.text += against text +=, make 10,000 pieces@@. Globals and `nonlocal` names have the same problem.
- A local variable that an inner function also uses: @@ratio: text used by an inner function against text +=, make 10,000 pieces@@.
- `text = text + a + b`: @@ratio: text = text + a + b against text +=, make 10,000 pieces@@. Write `text += a + b`.

With 1,000 pieces the first was only @@ratio: self.text += against text +=, make 1,000 pieces@@, so a test with little data doesn't show it.

```python
text = "".join([render(row) for row in rows])
text = "".join(pieces)  # when the pieces are in a list already

parts = []  # when the loop does more than that
for row in rows:
    parts.append(render(row))
text = "".join(parts)
```

## Use it when

- A loop puts together more than a handful of pieces.
- The text is kept on an object, or in a dict or list, while it grows. Keep a list of parts there and join it when someone asks for the text.

## Don't use it when

- You combine a few values. [An f-string](../formatting/README.md) is easier to read.
- You write to a file. Write the pieces, without building one string first.
- Working code uses `+=` on a plain local variable outside a hot path.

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
