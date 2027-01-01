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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| is this order paid? | `text == PAID` | 13.7 µs ±7%, baseline | 8.54 µs ±10%, baseline | 19.4 µs ±21%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 20.8 µs ±6%, 1.52× slower | 16.3 µs ±1%, 1.90× slower | 26.5 µs ±18%, within noise |
| is this order paid? | `status is Status.PAID` | 14.5 µs ±18%, within noise | 7.83 µs ±1%, within noise | 16.5 µs ±10%, within noise |
| is this order paid? | `status.value == 'paid'` | 64.9 µs ±3%, 4.73× slower | 53.1 µs ±6%, 6.22× slower | 82.5 µs ±21%, 4.24× slower |
| text to member | `Status(text)` | 121 µs ±5%, baseline | 117 µs ±14%, baseline | 171 µs ±26%, baseline |
| text to member | `Status[name]` | 34.2 µs ±3%, 3.52× faster | 27.8 µs ±2%, 4.21× faster | 46.7 µs ±26%, 3.66× faster |
| text to member | `BY_VALUE[text], a dict` | 21.3 µs ±3%, 5.66× faster | 20.9 µs ±25%, 5.60× faster | 28.5 µs ±14%, 6.01× faster |
| member to text | `status.value` | 72.4 µs ±11%, baseline | 58.8 µs ±5%, baseline | 77.3 µs ±18%, baseline |
| member to text | `status._value_` | 19.1 µs ±26%, 3.79× faster | 16.3 µs ±27%, 3.60× faster | 20.4 µs ±8%, 3.78× faster |
| test a flag | `BOTH & WRITE, integers` | 12.7 µs ±14%, baseline | 8.62 µs ±7%, baseline | 13.6 µs ±3%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 275 µs ±7%, 21.69× slower | 264 µs ±14%, 30.68× slower | 285 µs ±3%, 20.97× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 56.5 µs ±3%, 4.45× slower | 47.3 µs ±6%, 5.49× slower | 64.9 µs ±22%, 4.78× slower |
| combine two flags and test one | `READ \| WRITE, integers` | 19.1 µs ±7%, baseline | 12.8 µs ±1%, baseline | 20.5 µs ±17%, baseline |
| combine two flags and test one | `Access.READ \| Access.WRITE` | 538 µs ±4%, 28.21× slower | 540 µs ±12%, 42.21× slower | 604 µs ±19%, 29.45× slower |
| combine two flags and test one | `IntFlag` | 690 µs ±5%, 36.15× slower | 784 µs ±18%, 61.28× slower | 859 µs ±22%, 41.92× slower |

Each variant does its operation 1,000 times. In the case "text to member", the same strings are used again and again, and Python remembers the hash of each. `status._value_` avoids the Python code behind `value`. It is documented, but meant for code inside an enum class, so keep it for the rare case where a profile shows `value`.

## Sources

- [`enum`](https://docs.python.org/3.15/library/enum.html)
