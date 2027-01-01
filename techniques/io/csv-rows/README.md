# Read large CSV files with `csv.reader`

`csv.DictReader` builds a dict for every row. `csv.reader` returns a list, and taking the column by its index was @@ratio: 4 columns, column index@@ faster for a file with four columns and @@ratio: 20 columns, column index@@ with 20. You can still find the column by name.

```python
rows = csv.reader(file)
amount = next(rows).index("amount")
total = sum([int(row[amount]) for row in rows if row])  # skip blank lines

for user_id, name, note, amount in filter(None, rows):  # or unpack each row
    ...
```

Keep the `if row`. `DictReader` skips blank lines, but `csv.reader` returns an empty list for each, and the index then raises `IndexError`.

## Use it when

- The file has hundreds of thousands of rows and you need a few columns.

## Don't use it when

- The file is small. `DictReader` is easier to read and doesn't break when columns move.
- Rows may be shorter than the header. `DictReader` fills the gaps with `None`, and an index raises `IndexError`.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `csv.DictReader` | 3.74 ms ±7% | baseline |
| default | `csv.reader, column index from header` | 1.45 ms ±3% | 2.58× faster |
| default | `csv.reader, unpack each row` | 1.48 ms ±3% | 2.53× faster |
| default + JIT | `csv.DictReader` | 3.64 ms ±2% | baseline |
| default + JIT | `csv.reader, column index from header` | 1.44 ms ±3% | 2.54× faster |
| default + JIT | `csv.reader, unpack each row` | 1.43 ms ±2% | 2.54× faster |
| free-threaded | `csv.DictReader` | 4.28 ms ±2% | baseline |
| free-threaded | `csv.reader, column index from header` | 1.52 ms ±2% | 2.81× faster |
| free-threaded | `csv.reader, unpack each row` | 1.59 ms ±2% | 2.69× faster |

## Sources

- [`csv`](https://docs.python.org/3.15/library/csv.html)
