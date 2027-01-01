# `Decimal` is fast enough for most money

`Decimal` has been written in C since Python 3.3, and costs little. Reading a price from text, multiplying it by a quantity and adding it to a total took @@time for one: read, multiply, add, write the total, Decimal@@. Integer cents were @@ratio: read, multiply, add, write the total, integer cents@@ faster at that, which saves @@seconds: the difference for a million prices@@ for a million prices.

The gain is in the arithmetic, where a loop over cents was @@ratio: multiply and add, integer cents@@ faster. If the prices are in a list of cents already, `math.sumprod` adds them up in C, @@ratio: multiply and add, math.sumprod(cents, quantities)@@ faster than the loop with `Decimal`. Given `Decimal` numbers, it gained only @@ratio: multiply and add, math.sumprod(Decimals, quantities)@@. Reading a price took @@time for one: read a price, Decimal(text)@@ with `Decimal(text)` and @@time for one: read a price, round(float(text) * 100)@@ with `round(float(text) * 100)`. Writing a price was @@ratio: write a price, integer cents@@ slower with cents, because it takes several steps in Python. So a program that writes every price it reads gains nothing.

```python
def format_cents(cents):
    units, rest = divmod(abs(cents), 100)  # -150 // 100 would be -2
    return f"{'-' if cents < 0 else ''}{units:,}.{rest:02}"


cents = [round(float(text) * 100) for text in texts]  # drops a third decimal without an error
print(format_cents(math.sumprod(cents, quantities)))
```

## Use it when

- You calculate with the same millions of prices again and again, and all of them have two decimals. Keep them as cents, and hand whole lists to `math.sumprod` or arrays to [NumPy](../numpy/README.md).

## Don't use it when

- Each price is read, changed and written again. Keep `Decimal`.
- Prices have different numbers of decimals, or you divide and round by rules. `Decimal` is made for that, and a mistake costs more than the time.
- The numbers come out of a database as `Decimal` anyway.
- You think of floats. They are as fast as integers, but can't represent most prices, so sums can be off by a cent.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 8 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read, multiply, add, write the total | `Decimal` | 223 µs ±1%, baseline | 214 µs ±1%, baseline | 273 µs ±1%, baseline |
| read, multiply, add, write the total | `integer cents` | 95.1 µs ±1%, 2.34× faster | 89.2 µs ±18%, 2.40× faster | 105 µs ±0%, 2.60× faster |
| multiply and add | `Decimal` | 137 µs ±14%, baseline | 126 µs ±2%, baseline | 160 µs ±1%, baseline |
| multiply and add | `integer cents` | 28.3 µs ±1%, 4.82× faster | 22.2 µs ±1%, 5.69× faster | 33 µs ±2%, 4.86× faster |
| multiply and add | `math.sumprod(cents, quantities)` | 9.31 µs ±2%, 14.67× faster | 9.24 µs ±2%, 13.67× faster | 9.62 µs ±1%, 16.69× faster |
| multiply and add | `math.sumprod(Decimals, quantities)` | 116 µs ±1%, 1.18× faster | 116 µs ±2%, 1.09× faster | 137 µs ±2%, 1.17× faster |
| multiply and add | `float, rounded at the end` | 29 µs ±1%, 4.71× faster | 22.6 µs ±14%, 5.60× faster | 33.1 µs ±2%, 4.85× faster |
| read a price | `Decimal(text)` | 78.5 µs ±11%, baseline | 78.3 µs ±12%, baseline | 87.2 µs ±3%, baseline |
| read a price | `text to integer cents` | 138 µs ±4%, 1.76× slower | 116 µs ±2%, 1.48× slower | 138 µs ±3%, 1.58× slower |
| read a price | `round(float(text) * 100)` | 85 µs ±24%, within noise | 69.4 µs ±1%, within noise | 79 µs ±1%, 1.10× faster |
| write a price | `f"{price:,.2f}", Decimal` | 135 µs ±3%, baseline | 132 µs ±11%, baseline | 142 µs ±1%, baseline |
| write a price | `integer cents` | 310 µs ±0%, 2.30× slower | 289 µs ±6%, 2.19× slower | 329 µs ±1%, 2.32× slower |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 200 µs ±1%, baseline | 200 µs ±1%, baseline | 227 µs ±1%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 183 µs ±2%, 1.09× faster | 189 µs ±13%, within noise | 209 µs ±1%, 1.09× faster |

Each variant handles 1,000 prices. Parsing prices in JSON took @@time: json.loads(text, parse_float=Decimal)@@ with `parse_float=Decimal` and @@time: json.loads(text), then round to cents@@ with rounding to cents. It leaves a whole number such as `5` as an `int`.

## Sources

- [`decimal`](https://docs.python.org/3.15/library/decimal.html)
- [What's New in Python 3.3: decimal](https://docs.python.org/3/whatsnew/3.3.html#decimal), on the version in C
- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod)
- [`json.loads(parse_float=)`](https://docs.python.org/3.15/library/json.html#json.load)
