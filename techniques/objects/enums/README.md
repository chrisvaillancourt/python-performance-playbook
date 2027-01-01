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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 22 of 48 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| is this order paid? | `text == PAID` | 14.3 µs ±16%, baseline | 10.8 µs ±35%, baseline | 16.2 µs ±16%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 21.1 µs ±5%, 1.47× slower | 17.5 µs ±19%, within noise | 22.7 µs ±1%, 1.40× slower |
| is this order paid? | `status is Status.PAID` | 14.2 µs ±17%, within noise | 8.37 µs ±18%, within noise | 16.9 µs ±21%, within noise |
| is this order paid? | `status.value == 'paid'` | 64.7 µs ±1%, 4.51× slower | 58.6 µs ±23%, 5.43× slower | 65.8 µs ±1%, 4.05× slower |
| text to member | `Status(text)` | 133 µs ±29%, baseline | 128 µs ±29%, baseline | 135 µs ±3%, baseline |
| text to member | `BY_VALUE[text], a dict` | 21.5 µs ±2%, 6.22× faster | 17.5 µs ±1%, 7.33× faster | 27.1 µs ±3%, 5.00× faster |
| split a line, text to member | `Status(text)` | 157 µs ±18%, baseline | 137 µs ±2%, baseline | 171 µs ±2%, baseline |
| split a line, text to member | `BY_VALUE[text], a dict` | 45.6 µs ±8%, 3.45× faster | 41.7 µs ±6%, 3.29× faster | 62 µs ±13%, 2.75× faster |
| member to text | `status.value` | 71.8 µs ±9%, baseline | 58.2 µs ±1%, baseline | 74.6 µs ±15%, baseline |
| member to text | `status._value_` | 17.1 µs ±4%, 4.21× faster | 14.3 µs ±9%, 4.07× faster | 20.7 µs ±9%, 3.60× faster |
| test a flag | `BOTH & WRITE, integers` | 12.1 µs ±1%, baseline | 8.84 µs ±14%, baseline | 14.9 µs ±23%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 297 µs ±22%, 24.57× slower | 274 µs ±17%, 31.03× slower | 282 µs ±1%, 18.98× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 57 µs ±9%, 4.71× slower | 46.7 µs ±3%, 5.28× slower | 59 µs ±1%, 3.97× slower |
| combine two flags and test one | `integers` | 18.5 µs ±1%, baseline | 12.8 µs ±1%, baseline | 19.8 µs ±11%, baseline |
| combine two flags and test one | `Flag` | 572 µs ±21%, 30.84× slower | 594 µs ±24%, 46.24× slower | 562 µs ±2%, 28.35× slower |
| combine two flags and test one | `IntFlag` | 733 µs ±23%, 39.50× slower | 698 µs ±12%, 54.36× slower | 750 µs ±1%, 37.85× slower |

Each variant does its operation 1,000 times. In the case "text to member", the same strings are used again and again, and Python remembers the hash of each. `status._value_` avoids the Python code behind `value`. It is documented, but meant for code inside an enum class, so keep it for the rare case where a profile shows `value`.

## Sources

- [`enum`](https://docs.python.org/3.15/library/enum.html)
