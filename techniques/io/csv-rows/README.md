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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 6 of 15 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 4 columns | `csv.DictReader` | 4.69 ms ±24%, baseline | 3.89 ms ±5%, baseline | 4.51 ms ±1%, baseline |
| 4 columns | `csv.reader, column index from header` | 1.56 ms ±3%, 3.01× faster | 1.51 ms ±6%, 2.57× faster | 1.78 ms ±18%, 2.54× faster |
| 4 columns | `csv.reader, unpack each row` | 1.61 ms ±3%, 2.92× faster | 1.61 ms ±5%, 2.42× faster | 2.07 ms ±22%, 2.18× faster |
| 20 columns | `csv.DictReader` | 10.7 ms ±1%, baseline | 11.4 ms ±15%, baseline | 14.4 ms ±24%, baseline |
| 20 columns | `csv.reader, column index from header` | 5.57 ms ±2%, 1.92× faster | 6.05 ms ±22%, 1.88× faster | 6.24 ms ±5%, 2.30× faster |

## Sources

- [`csv`](https://docs.python.org/3.15/library/csv.html)
