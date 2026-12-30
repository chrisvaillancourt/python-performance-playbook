# Don't expect much from a dispatch dict with a few branches

Replacing an `if`/`elif` chain with a dict of handlers is common advice. With six names it was 1.36× faster when the last branch matched and 1.37× slower when the first one did. For an even mix of names the gain was 1.08×. With the JIT on, the dict was slower in all three cases.

`match` doesn't help either. On strings and numbers it runs the same tests in the same order as `if`/`elif`, and it was never faster here.

```python
# Fine for a handful of branches: the most common one first
if command == "read":
    ...
elif command == "create":
    ...

# Better when there are many, or when the table is built at run time
HANDLERS = {"create": create, "read": read, "update": update}
handler = HANDLERS.get(command, unknown)
```

Each branch that fails costs about 5 ns, so the chain gets slower with every branch before the right one. The dict costs the same for any number of names.

## Use it when

- There are dozens of branches, and no single one takes most of the traffic.
- Other modules add handlers, or the branches map names to data. Then the dict is the better design anyway.

## Don't use it when

- There are only a few branches, or one is much more common than the others.
- You want to make `if`/`elif` faster by writing `match`. Use `match` to take structures apart.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| always the first | `if / elif` | 23.8 µs ±1%, baseline | 15.6 µs ±2%, baseline | 24.6 µs ±1%, baseline |
| always the first | `match` | 25.3 µs ±2%, 1.06× slower | 15.6 µs ±2%, within noise | 26.1 µs ±1%, 1.06× slower |
| always the first | `dict.get()` | 32.7 µs ±1%, 1.37× slower | 24.4 µs ±1%, 1.57× slower | 33.2 µs ±1%, 1.35× slower |
| always the last | `if / elif` | 48.2 µs ±2%, baseline | 24 µs ±1%, baseline | 49.3 µs ±1%, baseline |
| always the last | `match` | 49.8 µs ±1%, 1.03× slower | 25.4 µs ±1%, 1.06× slower | 52.2 µs ±1%, 1.06× slower |
| always the last | `dict.get()` | 35.4 µs ±2%, 1.36× faster | 27.5 µs ±2%, 1.14× slower | 36.5 µs ±2%, 1.35× faster |
| mixed | `if / elif` | 37.5 µs ±2%, baseline | 24.9 µs ±2%, baseline | 39.2 µs ±2%, baseline |
| mixed | `match` | 41.4 µs ±2%, 1.10× slower | 25.3 µs ±0%, within noise | 44.1 µs ±2%, 1.13× slower |
| mixed | `dict.get()` | 34.7 µs ±3%, 1.08× faster | 27.7 µs ±5%, 1.11× slower | 37 µs ±4%, within noise |

Each run dispatches 1,000 names over six branches.

## Sources

- [The `match` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-match-statement)
