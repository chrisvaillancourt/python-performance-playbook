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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read, multiply, add, write the total | `Decimal` | 231 µs ±7%, baseline | 317 µs ±17%, baseline | 278 µs ±5%, baseline |
| read, multiply, add, write the total | `integer cents` | 105 µs ±21%, 2.20× faster | 89.2 µs ±17%, 3.56× faster | 121 µs ±23%, 2.30× faster |
| multiply and add | `Decimal` | 140 µs ±14%, baseline | 132 µs ±12%, baseline | 183 µs ±22%, baseline |
| multiply and add | `integer cents` | 29.6 µs ±18%, 4.74× faster | 26.4 µs ±15%, 4.98× faster | 33.7 µs ±2%, 5.42× faster |
| multiply and add | `float, rounded at the end` | 29.2 µs ±4%, 4.81× faster | 29.7 µs ±20%, 4.43× faster | 40 µs ±23%, 4.57× faster |
| read a price | `Decimal(text)` | 78.7 µs ±4%, baseline | 102 µs ±24%, baseline | 105 µs ±26%, baseline |
| read a price | `text to integer cents` | 166 µs ±29%, 2.10× slower | 149 µs ±22%, within noise | 158 µs ±22%, within noise |
| read a price | `round(float(text) * 100)` | 86 µs ±24%, within noise | 95.5 µs ±21%, within noise | 91.5 µs ±27%, within noise |
| read a price | `float(text)` | 51.7 µs ±29%, 1.52× faster | 41.4 µs ±9%, 2.45× faster | 50.8 µs ±18%, 2.06× faster |
| write a price | `f"{price:,.2f}", Decimal` | 163 µs ±22%, baseline | 156 µs ±25%, baseline | 161 µs ±20%, baseline |
| write a price | `integer cents` | 331 µs ±15%, 2.04× slower | 301 µs ±10%, 1.93× slower | 381 µs ±21%, 2.37× slower |
| write a price | `f"{price:,.2f}", float` | 213 µs ±18%, within noise | 213 µs ±16%, within noise | 218 µs ±14%, within noise |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 212 µs ±9%, baseline | 263 µs ±24%, baseline | 256 µs ±18%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 238 µs ±25%, within noise | 191 µs ±8%, within noise | 255 µs ±26%, within noise |
| prices in JSON | `json.loads(text), floats` | 167 µs ±24%, within noise | 132 µs ±5%, 1.99× faster | 158 µs ±9%, 1.62× faster |

Each variant handles 1,000 prices. Parsing prices in JSON took @@time: json.loads(text, parse_float=Decimal)@@ with `parse_float=Decimal` and @@time: json.loads(text), then round to cents@@ with rounding to cents. It leaves a whole number such as `5` as an `int`.

## Sources

- [`decimal`](https://docs.python.org/3.15/library/decimal.html)
- [What's New in Python 3.3: decimal](https://docs.python.org/3/whatsnew/3.3.html#decimal), on the version in C
- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod)
- [`json.loads(parse_float=)`](https://docs.python.org/3.15/library/json.html#json.load)
