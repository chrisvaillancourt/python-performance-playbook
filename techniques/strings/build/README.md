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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| make 1,000 pieces | `text += f"row {i}\n"` | 84.2 µs ±2%, baseline | 81.3 µs ±1%, baseline | 81.2 µs ±2%, baseline |
| make 1,000 pieces | `parts.append(...), then join` | 70.7 µs ±2%, 1.19× faster | 64.7 µs ±1%, 1.26× faster | 79.3 µs ±18%, within noise |
| make 1,000 pieces | `"".join([... for i in ...])` | 66.8 µs ±1%, 1.26× faster | 63.8 µs ±1%, 1.27× faster | 69.3 µs ±2%, 1.17× faster |
| make 1,000 pieces | `self.text += ...` | 142 µs ±1%, 1.69× slower | 133 µs ±2%, 1.63× slower | 126 µs ±2%, 1.55× slower |
| make 1,000 pieces | `text += ..., an inner function uses text` | 140 µs ±5%, 1.66× slower | 143 µs ±19%, 1.75× slower | 121 µs ±2%, 1.49× slower |
| make 1,000 pieces | `text = text + f"row {i}\n"` | 86.3 µs ±7%, within noise | 82.8 µs ±6%, within noise | 81.3 µs ±2%, within noise |
| make 1,000 pieces | `text = text + f"row {i}" + "\n"` | 203 µs ±2%, 2.41× slower | 192 µs ±3%, 2.37× slower | 159 µs ±3%, 1.95× slower |
| make 10,000 pieces | `text += f"row {i}\n"` | 911 µs ±4%, baseline | 884 µs ±1%, baseline | 897 µs ±3%, baseline |
| make 10,000 pieces | `parts.append(...), then join` | 765 µs ±3%, 1.19× faster | 716 µs ±1%, 1.23× faster | 830 µs ±6%, within noise |
| make 10,000 pieces | `"".join([... for i in ...])` | 782 µs ±21%, within noise | 718 µs ±6%, 1.23× faster | 753 µs ±1%, 1.19× faster |
| make 10,000 pieces | `self.text += ...` | 10.5 ms ±2%, 11.49× slower | 10.5 ms ±1%, 11.94× slower | 11 ms ±1%, 12.26× slower |
| make 10,000 pieces | `text += ..., an inner function uses text` | 10.5 ms ±1%, 11.50× slower | 10.3 ms ±3%, 11.69× slower | 11 ms ±1%, 12.23× slower |
| make 10,000 pieces | `text = text + f"row {i}\n"` | 890 µs ±1%, within noise | 885 µs ±1%, within noise | 872 µs ±1%, within noise |
| make 10,000 pieces | `text = text + f"row {i}" + "\n"` | 20.3 ms ±1%, 22.24× slower | 20.3 ms ±1%, 22.95× slower | 20.8 ms ±1%, 23.15× slower |
| 1,000 ready pieces | `text += piece` | 28.1 µs ±1%, baseline | 25.2 µs ±2%, baseline | 26.1 µs ±23%, baseline |
| 1,000 ready pieces | `"".join(pieces)` | 2.91 µs ±0%, 9.64× faster | 2.95 µs ±5%, 8.57× faster | 3.1 µs ±1%, 8.42× faster |

## Sources

- [`str.join`](https://docs.python.org/3.15/builtins/stdtypes.html#str.join)
- [Common Sequence Operations: note 6 on concatenation](https://docs.python.org/3.15/builtins/stdtypes.html#common-sequence-operations)
