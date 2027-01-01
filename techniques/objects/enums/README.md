# Know which enum operations are slow

Comparing enum members with `is` costs no more than comparing two strings. Three other operations run Python code inside the `enum` module, and show up when they happen for every record:

- **Combining and testing flags.** `(Access.READ | Access.WRITE) & Access.WRITE` took @@time for one: combine two flags and test one, Flag@@, @@ratio: Flag@@ as long as with integers. With `IntFlag` it was @@ratio: IntFlag@@. If the combination exists already, `Access.WRITE in READ_WRITE` took @@time for one: Access.WRITE in READ_WRITE@@, @@its ratio@@ as long as with integers, and `&` took @@time for one: READ_WRITE & Access.WRITE@@. For more than one flag the two mean different things: `(A | B) in flags` is true if both are set, `flags & (A | B)` if any of them is.
- **Turning a value into a member.** `Status(text)` took @@time for one: text to member, Status(text)@@. A dict from values to members was @@ratio: text to member, BY_VALUE[text]@@ faster, and @@ratio: split a line, BY_VALUE[text]@@ with the time to split the texts from a line.
- **Reading `status.value`** took @@time for one: member to text, status.value@@, so `status.value == "paid"` was @@ratio: status.value == 'paid'@@ slower than comparing the text itself. Compare members in place of values.

```python
if status is Status.PAID:
    ...  # good
status = BY_VALUE[text]  # instead of Status(text), in a hot loop. See below
READ_WRITE = Access.READ | Access.WRITE  # once, not for every test
```

For a text that is no value, the dict raises `KeyError` and not `ValueError`, and it doesn't call `_missing_`.

## Use it when

- You turn text into members, or combine flags, for thousands of records.

## Don't use it when

- The operation runs a few times for each request. An enum is worth more than the nanoseconds.
- You compare members with `is`. That is fast already.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 33 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| is this order paid? | `text == PAID` | 14.3 µs ±12%, baseline | 9.86 µs ±29%, baseline | 17.6 µs ±26%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 22.5 µs ±17%, 1.57× slower | 20.3 µs ±33%, 2.06× slower | 27.1 µs ±22%, within noise |
| is this order paid? | `status is Status.PAID` | 13.3 µs ±0%, within noise | 9.16 µs ±23%, within noise | 17.7 µs ±15%, within noise |
| is this order paid? | `status.value == 'paid'` | 64.8 µs ±2%, 4.54× slower | 55.6 µs ±14%, 5.63× slower | 91.8 µs ±28%, 5.20× slower |
| text to member | `Status(text)` | 121 µs ±4%, baseline | 118 µs ±5%, baseline | 144 µs ±16%, baseline |
| text to member | `BY_VALUE[text], a dict` | 23.1 µs ±23%, 5.23× faster | 18.3 µs ±15%, 6.44× faster | 32 µs ±23%, 4.52× faster |
| split a line, text to member | `Status(text)` | 150 µs ±4%, baseline | 162 µs ±28%, baseline | 197 µs ±22%, baseline |
| split a line, text to member | `BY_VALUE[text], a dict` | 44.9 µs ±1%, 3.34× faster | 42.4 µs ±10%, 3.82× faster | 61.6 µs ±2%, 3.20× faster |
| member to text | `status.value` | 69.2 µs ±2%, baseline | 65.5 µs ±23%, baseline | 75.8 µs ±8%, baseline |
| member to text | `status._value_` | 17.6 µs ±10%, 3.94× faster | 16.5 µs ±29%, 3.97× faster | 20.8 µs ±7%, 3.65× faster |
| test a flag | `BOTH & WRITE, integers` | 13.3 µs ±23%, baseline | 8.59 µs ±8%, baseline | 13.5 µs ±1%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 348 µs ±30%, 26.26× slower | 322 µs ±24%, 37.44× slower | 326 µs ±26%, 24.05× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 62.5 µs ±26%, 4.71× slower | 57.7 µs ±25%, 6.72× slower | 66.3 µs ±24%, 4.90× slower |
| combine two flags and test one | `integers` | 21.4 µs ±21%, baseline | 17.6 µs ±25%, baseline | 20.4 µs ±9%, baseline |
| combine two flags and test one | `Flag` | 548 µs ±6%, 25.59× slower | 692 µs ±23%, 39.34× slower | 638 µs ±27%, 31.30× slower |
| combine two flags and test one | `IntFlag` | 770 µs ±23%, 35.94× slower | 768 µs ±22%, 43.67× slower | 828 µs ±24%, 40.62× slower |

Each variant does its operation 1,000 times. In the case "text to member", the same strings are used again and again, and Python remembers the hash of each. `status._value_` avoids the Python code behind `value`. It is documented, but meant for code inside an enum class, so keep it for the rare case where a profile shows `value`.

## Sources

- [`enum`](https://docs.python.org/3.15/library/enum.html)
