# Read large CSV files with `csv.reader`

`csv.DictReader` builds a dict for every row. `csv.reader` returns a list, and taking the column by its index was 2.5 to 3× faster for a file with four columns and 1.87× with 20. You can still find the column by name.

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
- The file may be empty, without even a header. `next(rows)` then raises `StopIteration`, where `DictReader` gives no rows.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 15 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| 4 columns | `csv.DictReader` | 4.12 ms ±14%, baseline | 3.98 ms ±9%, baseline | 4.54 ms ±2%, baseline |
| 4 columns | `csv.reader, column index from header` | 1.62 ms ±11%, 2.54× faster | 1.56 ms ±12%, 2.55× faster | 1.67 ms ±3%, 2.72× faster |
| 4 columns | `csv.reader, unpack each row` | 1.64 ms ±7%, 2.51× faster | 1.62 ms ±8%, 2.45× faster | 1.9 ms ±15%, 2.39× faster |
| 20 columns | `csv.DictReader` | 10.6 ms ±4%, baseline | 10.5 ms ±9%, baseline | 12.8 ms ±8%, baseline |
| 20 columns | `csv.reader, column index from header` | 5.69 ms ±9%, 1.87× faster | 5.38 ms ±5%, 1.96× faster | 7.75 ms ±22%, 1.66× faster |

## Sources

- [`csv`](https://docs.python.org/3.15/library/csv.html)
