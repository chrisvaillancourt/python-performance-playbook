# Don't expect much from a dispatch dict with a few branches

Replacing an `if`/`elif` chain with a dict of functions is common advice. With six names, it was @@ratio: six names, each with its own code, the dict of functions@@ than code written into the branches, because every name now costs a function call. With thirty names it was @@ratio: thirty names, each with its own code@@, and @@the same with the JIT@@ with the JIT.

A dict that only looks up a value is the better case: @@ratio: six names, mixed, TABLE[name]@@ for an even mix of six names and @@ratio: thirty names, TABLE[name]@@ for thirty. If the first branch matched every time, it was @@ratio: six names, always the first, TABLE[name]@@.

`match` doesn't help. On strings and numbers it runs the same tests in the same order as `if`/`elif`, and took @@ratio: six names, mixed, match@@ here.

```python
# Values: look them up. TABLE.get(name, default) is a little slower than TABLE[name]
TABLE = {"create": 201, "read": 200, "delete": 204}
status = TABLE[command]

# A handful of branches with code: the most common one first
if command == "read":
    ...
elif command == "create":
    ...

# Dozens of them, or a table that is built at run time
HANDLERS = {"create": create, "read": read, "update": update}
HANDLERS[command](request)
```

Each branch that fails costs about @@time: six names, if / elif, (always the last − always the first) / 5 / 1,000@@. The dict costs the same for any number of names. Names that come from a file or a request are new strings, and the dict has to hash each of them first. That changed its result for six names to @@ratio: six names, cut out of a line, TABLE[name]@@.

## Use it when

- The branches map names to values.
- There are dozens of branches, and no single one takes most of the traffic.
- Other modules add handlers. Then the dict is the better design anyway.

## Don't use it when

- There are only a few branches with code, or one is much more common than the others.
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

Each run picks a branch for 1,000 names.

## Sources

- [The `match` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-match-statement)
