# Don't expect much from a dispatch dict with a few branches

Replacing an `if`/`elif` chain with a dict of functions is common advice. With six names in random order, it was no more than 1.04× faster than code written into the branches, because every name now costs a function call. With the JIT it was 1.3 to 1.5× slower. With thirty names it was 2.2 to 2.3× faster, but only 1.10× with the JIT.

Random order is the hard case for `if`/`elif`, because the processor can't guess which branch comes next. An [earlier run](../../../runs/functions/dispatch.jsonl) repeated one list of 1,000 names, which the processor could learn. There the dict of functions was 1.13× slower for six names.

A dict that only looks up a value is the better case. It was about 1.6× faster for an even mix of six names and 3.6 to 3.7× for thirty. With the JIT it was 1.49× and 2.6 to 3.1×. If the first branch matched every time, the dict was a little slower, 1.28× with the JIT.

`match` doesn't help. On strings and numbers it runs the same tests in the same order as `if`/`elif`. It took 1.07 to 1.10× as long here, and was level with the JIT.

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

Each branch that fails costs about 5 ns. The dict costs the same for any number of names. Names that come from a file or a request are new strings, and the dict has to hash each of them first. With the time to cut the names out of a line, the dict was only 1.1 to 1.2× faster for six names.

## Use it when

- The branches map names to values.
- There are dozens of branches, and no single one takes most of the traffic.
- Other modules add handlers. Then the dict is the better design anyway.

## Don't use it when

- There are only a few branches with code, or one is much more common than the others.
- You want to make `if`/`elif` faster by writing `match`. Use `match` to take structures apart.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| six names, always the first | `if / elif` | 24.1 µs ±0%, baseline | 16.3 µs ±7%, baseline | 25.9 µs ±0%, baseline |
| six names, always the first | `TABLE[name]` | 26.6 µs ±1%, 1.10× slower | 20.8 µs ±0%, 1.28× slower | 29.1 µs ±0%, 1.12× slower |
| six names, always the last | `if / elif` | 48.2 µs ±1%, baseline | 25.6 µs ±8%, baseline | 51.7 µs ±0%, baseline |
| six names, always the last | `TABLE[name]` | 31.4 µs ±19%, 1.53× faster | 24 µs ±3%, within noise | 32.4 µs ±2%, 1.59× faster |
| six names, mixed | `if / elif` | 51.8 µs ±1%, baseline | 38.5 µs ±7%, baseline | 55.8 µs ±2%, baseline |
| six names, mixed | `match` | 55.4 µs ±0%, 1.07× slower | 39.8 µs ±1%, within noise | 59.6 µs ±0%, 1.07× slower |
| six names, mixed | `TABLE[name]` | 33.2 µs ±5%, 1.56× faster | 25.8 µs ±7%, 1.49× faster | 35.5 µs ±9%, 1.57× faster |
| six names, mixed | `TABLE.get(name, 0)` | 39.8 µs ±8%, 1.30× faster | 31.9 µs ±8%, 1.21× faster | 39.9 µs ±6%, 1.40× faster |
| six names, cut out of a line | `if / elif` | 83.1 µs ±0%, baseline | 69.3 µs ±0%, baseline | 93.3 µs ±1%, baseline |
| six names, cut out of a line | `TABLE[name]` | 71 µs ±2%, 1.17× faster | 62.7 µs ±4%, 1.10× faster | 80.8 µs ±3%, 1.16× faster |
| six names, each with its own code | `if / elif with the code` | 56.2 µs ±0%, baseline | 42.9 µs ±4%, baseline | 59.6 µs ±1%, baseline |
| six names, each with its own code | `if / elif with function calls` | 70.4 µs ±16%, 1.25× slower | 51.8 µs ±6%, 1.21× slower | 72.7 µs ±3%, 1.22× slower |
| six names, each with its own code | `HANDLERS[name](value)` | 55.2 µs ±2%, within noise | 57.1 µs ±1%, 1.33× slower | 55.4 µs ±2%, 1.08× faster |
| thirty names | `if / elif` | 129 µs ±0%, baseline | 87.3 µs ±9%, baseline | 136 µs ±1%, baseline |
| thirty names | `TABLE[name]` | 34.6 µs ±7%, 3.74× faster | 28.5 µs ±6%, 3.06× faster | 42.2 µs ±31%, 3.23× faster |
| thirty names, each with its own code | `if / elif with the code` | 131 µs ±1%, baseline | 90.9 µs ±0%, baseline | 150 µs ±20%, baseline |
| thirty names, each with its own code | `HANDLERS[name](value)` | 56.3 µs ±2%, 2.32× faster | 82.9 µs ±2%, 1.10× faster | 68.7 µs ±18%, 2.18× faster |

Each run picks a branch for 1,000 names. Mixed names are in random order, and the runs take fifty different lists in turn.

## Sources

- [The `match` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-match-statement)
