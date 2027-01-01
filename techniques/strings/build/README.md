# Build strings with `join`, and use `+=` only on a plain local variable

For 1,000 pieces that the loop makes itself, `"".join([...])` was @@default: make 1,000 pieces / "".join([... for i in ...])@@ than `text += piece`, and appending to a list first was @@default: make 1,000 pieces / parts.append(...), then join@@. When the pieces are in a list already, joining them was @@default: 1,000 ready pieces / "".join(pieces)@@.

So `+=` is not the disaster it is said to be, but only in one case: a plain local variable that gets one piece in each statement. There, CPython extends the string in place as long as nothing else refers to it. `text = text + piece` works the same way, and took about as long (@@default: make 10,000 pieces / text = text + f"row {i}\n"@@). Everything else copies the whole text at every step. With 10,000 pieces, these were slower than the plain local variable:

- `self.text += piece`: @@default: make 10,000 pieces / self.text += ...@@. Globals and `nonlocal` names have the same problem.
- A local variable that an inner function also uses: @@default: make 10,000 pieces / text += ..., an inner function uses text@@.
- `text = text + a + b`: @@default: make 10,000 pieces / text = text + f"row {i}" + "\n"@@. Write `text += a + b`.

With 1,000 pieces the first was only @@default: make 1,000 pieces / self.text += ...@@, so a test with little data doesn't show it.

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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 6 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| make 1,000 pieces | `text += f"row {i}\n"` | 84.3 µs ±1%, baseline | 83.4 µs ±6%, baseline | 81.5 µs ±2%, baseline |
| make 1,000 pieces | `parts.append(...), then join` | 70.3 µs ±1%, 1.20× faster | 67.1 µs ±14%, 1.24× faster | 74.8 µs ±1%, 1.09× faster |
| make 1,000 pieces | `"".join([... for i in ...])` | 67.1 µs ±1%, 1.26× faster | 66.7 µs ±14%, 1.25× faster | 72.8 µs ±19%, within noise |
| make 1,000 pieces | `self.text += ...` | 142 µs ±1%, 1.68× slower | 133 µs ±2%, 1.60× slower | 127 µs ±9%, 1.56× slower |
| make 1,000 pieces | `text += ..., an inner function uses text` | 138 µs ±1%, 1.63× slower | 131 µs ±1%, 1.58× slower | 131 µs ±22%, 1.61× slower |
| make 1,000 pieces | `text = text + f"row {i}" + "\n"` | 206 µs ±1%, 2.44× slower | 220 µs ±36%, 2.64× slower | 156 µs ±1%, 1.92× slower |
| make 10,000 pieces | `text += f"row {i}\n"` | 904 µs ±2%, baseline | 898 µs ±1%, baseline | 874 µs ±1%, baseline |
| make 10,000 pieces | `parts.append(...), then join` | 766 µs ±6%, 1.18× faster | 719 µs ±1%, 1.25× faster | 814 µs ±1%, 1.07× faster |
| make 10,000 pieces | `"".join([... for i in ...])` | 733 µs ±2%, 1.23× faster | 707 µs ±1%, 1.27× faster | 754 µs ±1%, 1.16× faster |
| make 10,000 pieces | `self.text += ...` | 10.5 ms ±2%, 11.65× slower | 10.6 ms ±3%, 11.81× slower | 10.9 ms ±1%, 12.49× slower |
| make 10,000 pieces | `text += ..., an inner function uses text` | 10.5 ms ±2%, 11.61× slower | 10.3 ms ±2%, 11.45× slower | 10.9 ms ±1%, 12.44× slower |
| make 10,000 pieces | `text = text + f"row {i}" + "\n"` | 20.3 ms ±1%, 22.50× slower | 20.3 ms ±1%, 22.59× slower | 20.8 ms ±1%, 23.80× slower |
| 1,000 ready pieces | `text += piece` | 28.8 µs ±12%, baseline | 25.3 µs ±2%, baseline | 24.2 µs ±0%, baseline |
| 1,000 ready pieces | `parts.append(piece), then join` | 14.2 µs ±1%, 2.03× faster | 9.74 µs ±1%, 2.60× faster | 25.8 µs ±0%, 1.06× slower |
| 1,000 ready pieces | `"".join(pieces)` | 2.97 µs ±2%, 9.69× faster | 2.92 µs ±1%, 8.66× faster | 3.11 µs ±1%, 7.78× faster |

## Sources

- [`str.join`](https://docs.python.org/3.15/builtins/stdtypes.html#str.join)
- [Common Sequence Operations: note 6 on concatenation](https://docs.python.org/3.15/builtins/stdtypes.html#common-sequence-operations)
