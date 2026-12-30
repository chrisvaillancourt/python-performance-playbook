# Know which enum operations are slow

Comparing enum members with `is` costs no more than comparing two strings. Three other operations run Python code inside the `enum` module, and show up when they happen for every record:

- **Combining and testing flags.** `(Access.READ | Access.WRITE) & Access.WRITE` took 0.6 µs, 19.84× as long as with integers. With `IntFlag` it was 25.29×. If the combination exists already, `Access.WRITE in READ_WRITE` is the fastest test, 2.93× as long as with integers.
- **Turning a value into a member.** `Status(text)` took 127 ns. A dict from values to members was 5.94× faster.
- **Reading `status.value`** took 68 ns, so `status.value == "paid"` was 4.78× slower than comparing the text itself. Compare members in place of values.

```python
if status is Status.PAID:
    ...  # good
status = BY_VALUE[text]  # instead of Status(text), in a hot loop. Raises KeyError, not ValueError
READ_WRITE = Access.READ | Access.WRITE  # once, not for every test
```

## Use it when

- You turn text into members, or combine flags, for thousands of records.

## Don't use it when

- The operation runs a few times for each request. An enum is worth more than the nanoseconds.
- You compare members with `is`. That is fast already.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| is this order paid? | `text == PAID` | 14 µs ±19%, baseline | 8.58 µs ±13%, baseline | 15.4 µs ±2%, baseline |
| is this order paid? | `text == StatusText.PAID, a StrEnum` | 20.5 µs ±1%, 1.46× slower | 16.3 µs ±1%, 1.90× slower | 24.2 µs ±19%, 1.57× slower |
| is this order paid? | `status is Status.PAID` | 13.3 µs ±1%, within noise | 7.89 µs ±2%, within noise | 15.9 µs ±11%, within noise |
| is this order paid? | `status.value == 'paid'` | 67 µs ±17%, 4.78× slower | 56.5 µs ±15%, 6.59× slower | 69.9 µs ±15%, 4.54× slower |
| text to member | `Status(text)` | 127 µs ±18%, baseline | 115 µs ±3%, baseline | 139 µs ±13%, baseline |
| text to member | `Status[name]` | 35.2 µs ±12%, 3.60× faster | 27.9 µs ±3%, 4.13× faster | 42.7 µs ±15%, 3.26× faster |
| text to member | `BY_VALUE[text], a dict` | 21.3 µs ±3%, 5.94× faster | 18 µs ±10%, 6.40× faster | 27.5 µs ±11%, 5.06× faster |
| member to text | `status.value` | 68.4 µs ±1%, baseline | 64 µs ±19%, baseline | 77.7 µs ±15%, baseline |
| member to text | `status._value_` | 17.6 µs ±17%, 3.88× faster | 16.3 µs ±33%, 3.93× faster | 20.4 µs ±6%, 3.81× faster |
| test a flag | `BOTH & WRITE, integers` | 23.4 µs ±4%, baseline | 17.3 µs ±3%, baseline | 24.8 µs ±9%, baseline |
| test a flag | `READ_WRITE & Access.WRITE` | 295 µs ±19%, 12.62× slower | 267 µs ±3%, 15.42× slower | 307 µs ±16%, 12.41× slower |
| test a flag | `Access.WRITE in READ_WRITE` | 68.5 µs ±4%, 2.93× slower | 54.7 µs ±1%, 3.16× slower | 74.6 µs ±21%, 3.01× slower |
| combine two flags and test one | `READ | WRITE, integers` | 30 µs ±6%, baseline | 22.2 µs ±12%, baseline | 31.2 µs ±18%, baseline |
| combine two flags and test one | `Access.READ | Access.WRITE` | 595 µs ±19%, 19.84× slower | 541 µs ±11%, 24.38× slower | 599 µs ±19%, 19.17× slower |
| combine two flags and test one | `IntFlag` | 758 µs ±19%, 25.29× slower | 693 µs ±3%, 31.23× slower | 757 µs ±2%, 24.25× slower |

Each variant does its operation 1,000 times. `status._value_` avoids the Python code behind `value`. It is documented, but meant for code inside an enum class, so keep it for the rare case where a profile shows `value`.

## Sources

- [`enum`](https://docs.python.org/3.15/library/enum.html)
