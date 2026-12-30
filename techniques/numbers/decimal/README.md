# `Decimal` is fast enough for most money

`Decimal` has been written in C since Python 3.3, and costs little. Multiplying a price by a quantity and adding it up took 0.19 µs. Integer cents were 5.33× faster at that, and floats about the same.

But the other steps eat up that gain. Turning text into cents was 1.76× slower than `Decimal(text)`, and writing cents as text was 2.11× slower than formatting a `Decimal`, because both need several steps in Python. A program that reads, adds and writes each price once gains nothing from cents. They pay off if each price is used in many calculations.

```python
def format_cents(cents):
    units, rest = divmod(abs(cents), 100)  # -150 // 100 would be -2
    return f"{'-' if cents < 0 else ''}{units:,}.{rest:02}"


total = sum([cents * quantity for cents, quantity in lines])
print(format_cents(total))
```

## Use it when

- You calculate with the same millions of prices again and again, and all of them have the same number of decimals.

## Don't use it when

- Each price is read once, added up and written. Keep `Decimal`.
- Prices have different numbers of decimals, or you divide and round by rules. `Decimal` is made for that, and a mistake costs more than the time.
- The numbers come out of a database as `Decimal` anyway.
- You think of floats. They are as fast as integers, but can't represent most prices, so sums can be off by a cent.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| multiply and add | `Decimal` | 192 µs ±24%, baseline | 150 µs ±29%, baseline | 177 µs ±18%, baseline |
| multiply and add | `integer cents` | 36.1 µs ±26%, 5.33× faster | 22.9 µs ±9%, 6.55× faster | 36.2 µs ±18%, 4.90× faster |
| multiply and add | `float, rounded at the end` | 38.5 µs ±20%, 5.00× faster | 22.4 µs ±8%, 6.71× faster | 38.4 µs ±20%, 4.62× faster |
| read a price | `Decimal(text)` | 92.6 µs ±24%, baseline | 77.2 µs ±2%, baseline | 111 µs ±31%, baseline |
| read a price | `text to integer cents` | 163 µs ±23%, 1.76× slower | 120 µs ±5%, 1.56× slower | 162 µs ±18%, within noise |
| read a price | `float(text)` | 51.5 µs ±28%, 1.80× faster | 38.7 µs ±1%, 1.99× faster | 56.2 µs ±26%, 1.97× faster |
| write a price | `f"{price:,.2f}", Decimal` | 181 µs ±26%, baseline | 139 µs ±19%, baseline | 192 µs ±24%, baseline |
| write a price | `integer cents` | 382 µs ±22%, 2.11× slower | 359 µs ±29%, 2.58× slower | 478 µs ±24%, 2.49× slower |
| write a price | `f"{price:,.2f}", float` | 244 µs ±24%, within noise | 198 µs ±9%, 1.42× slower | 268 µs ±22%, within noise |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 216 µs ±16%, baseline | 206 µs ±8%, baseline | 330 µs ±23%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 195 µs ±10%, within noise | 200 µs ±18%, within noise | 270 µs ±26%, within noise |
| prices in JSON | `json.loads(text), floats` | 142 µs ±21%, 1.52× faster | 145 µs ±20%, 1.42× faster | 186 µs ±22%, 1.77× faster |

Each variant handles 1,000 prices. `parse_float=Decimal` in `json.loads` cost about as much as rounding floats to cents.

## Sources

- [`decimal`](https://docs.python.org/3.15/library/decimal.html)
- [What's New in Python 3.3: decimal](https://docs.python.org/3/whatsnew/3.3.html#decimal), on the version in C
- [`json.loads(parse_float=)`](https://docs.python.org/3.15/library/json.html#json.load)
