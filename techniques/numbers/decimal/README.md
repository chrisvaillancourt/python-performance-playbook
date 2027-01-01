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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 39 of 42 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| read, multiply, add, write the total | `Decimal` | 247 µs ±21%, baseline | 262 µs ±26%, baseline | 303 µs ±20%, baseline |
| read, multiply, add, write the total | `integer cents` | 116 µs ±28%, 2.13× faster | 133 µs ±25%, 1.97× faster | 114 µs ±21%, 2.66× faster |
| multiply and add | `Decimal` | 155 µs ±24%, baseline | 152 µs ±25%, baseline | 167 µs ±4%, baseline |
| multiply and add | `integer cents` | 31.2 µs ±18%, 4.98× faster | 28.2 µs ±25%, 5.38× faster | 36.6 µs ±19%, 4.56× faster |
| multiply and add | `math.sumprod(cents, quantities)` | 10.1 µs ±17%, 15.47× faster | 11.9 µs ±24%, 12.80× faster | 10.5 µs ±17%, 15.84× faster |
| multiply and add | `math.sumprod(Decimals, quantities)` | 137 µs ±24%, within noise | 118 µs ±10%, within noise | 160 µs ±22%, within noise |
| multiply and add | `float, rounded at the end` | 31.3 µs ±10%, 4.97× faster | 23.1 µs ±15%, 6.57× faster | 38.3 µs ±23%, 4.36× faster |
| read a price | `Decimal(text)` | 93.6 µs ±25%, baseline | 96.2 µs ±34%, baseline | 110 µs ±22%, baseline |
| read a price | `text to integer cents` | 194 µs ±24%, 2.07× slower | 129 µs ±23%, within noise | 162 µs ±27%, within noise |
| read a price | `round(float(text) * 100)` | 106 µs ±28%, within noise | 87.2 µs ±32%, within noise | 102 µs ±30%, within noise |
| write a price | `f"{price:,.2f}", Decimal` | 178 µs ±27%, baseline | 133 µs ±3%, baseline | 156 µs ±22%, baseline |
| write a price | `integer cents` | 380 µs ±23%, 2.13× slower | 314 µs ±23%, 2.36× slower | 343 µs ±3%, 2.19× slower |
| prices in JSON | `json.loads(text, parse_float=Decimal)` | 248 µs ±26%, baseline | 226 µs ±23%, baseline | 259 µs ±17%, baseline |
| prices in JSON | `json.loads(text), then round to cents` | 211 µs ±21%, within noise | 213 µs ±28%, within noise | 236 µs ±24%, within noise |

Each variant handles 1,000 prices. Parsing prices in JSON took @@time: json.loads(text, parse_float=Decimal)@@ with `parse_float=Decimal` and @@time: json.loads(text), then round to cents@@ with rounding to cents. It leaves a whole number such as `5` as an `int`.

## Sources

- [`decimal`](https://docs.python.org/3.15/library/decimal.html)
- [What's New in Python 3.3: decimal](https://docs.python.org/3/whatsnew/3.3.html#decimal), on the version in C
- [`math.sumprod`](https://docs.python.org/3.15/library/math.html#math.sumprod)
- [`json.loads(parse_float=)`](https://docs.python.org/3.15/library/json.html#json.load)
