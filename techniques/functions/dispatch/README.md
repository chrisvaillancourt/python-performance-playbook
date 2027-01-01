# Don't expect much from a dispatch dict with a few branches

Replacing an `if`/`elif` chain with a dict of functions is common advice. With six names in random order, it was only @@ratio, default: six names, each with its own code / HANDLERS[name](value)@@ faster than code written into the branches, because every name now costs a function call. With the JIT it was @@ratio, JIT: six names, each with its own code / HANDLERS[name](value)@@ slower. With thirty names it was @@ratio, default: thirty names, each with its own code / HANDLERS[name](value)@@ faster, but only @@ratio, JIT: thirty names, each with its own code / HANDLERS[name](value)@@ with the JIT.

Random order is the hard case for `if`/`elif`, because the processor can't guess which branch comes next. An [earlier run](../../../runs/functions/dispatch.jsonl) repeated one list of 1,000 names, which the processor could learn. There the dict of functions was 1.13× slower for six names.

A dict that only looks up a value is the better case. It was @@ratio, default: six names, mixed / TABLE[name]@@ faster for an even mix of six names and @@ratio, default: thirty names / TABLE[name]@@ for thirty. With the JIT it was @@ratio, JIT: six names, mixed / TABLE[name]@@ and @@ratio, JIT: thirty names / TABLE[name]@@. If the first branch matched every time, the dict was a little slower, @@ratio, JIT: six names, always the first / TABLE[name]@@ with the JIT.

`match` doesn't help. On strings and numbers it runs the same tests in the same order as `if`/`elif`. It took @@ratio, default: six names, mixed / match@@ as long here, and @@ratio, JIT: six names, mixed / match@@ with the JIT.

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

Each branch that fails costs about 5 ns. The dict costs the same for any number of names. Names that come from a file or a request are new strings, and the dict has to hash each of them first. With the time to cut the names out of a line, the dict was only @@ratio, default: six names, cut out of a line / TABLE[name]@@ faster for six names.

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
| six names, always the first | `if / elif` | 24 µs ±1%, baseline | 16 µs ±2%, baseline | 28.4 µs ±29%, baseline |
| six names, always the first | `TABLE[name]` | 26.4 µs ±1%, 1.10× slower | 20.4 µs ±4%, 1.28× slower | 28.8 µs ±1%, within noise |
| six names, always the last | `if / elif` | 49.2 µs ±10%, baseline | 24.9 µs ±2%, baseline | 51.7 µs ±0%, baseline |
| six names, always the last | `TABLE[name]` | 30.2 µs ±3%, 1.63× faster | 23.4 µs ±5%, within noise | 32.1 µs ±1%, 1.61× faster |
| six names, mixed | `if / elif` | 42.3 µs ±2%, baseline | 28.9 µs ±14%, baseline | 48.5 µs ±1%, baseline |
| six names, mixed | `match` | 48.2 µs ±1%, 1.14× slower | 30.3 µs ±2%, within noise | 55.1 µs ±0%, 1.13× slower |
| six names, mixed | `TABLE[name]` | 31.7 µs ±4%, 1.34× faster | 26.7 µs ±18%, within noise | 36.4 µs ±7%, 1.33× faster |
| six names, mixed | `TABLE.get(name, 0)` | 38.4 µs ±4%, 1.10× faster | 29.9 µs ±4%, within noise | 39.5 µs ±4%, 1.23× faster |
| six names, cut out of a line | `if / elif` | 72.4 µs ±0%, baseline | 56.3 µs ±1%, baseline | 85.4 µs ±1%, baseline |
| six names, cut out of a line | `TABLE[name]` | 66.7 µs ±2%, 1.09× faster | 56 µs ±3%, within noise | 77 µs ±2%, 1.11× faster |
| six names, each with its own code | `if / elif with the code` | 48.2 µs ±0%, baseline | 33.7 µs ±2%, baseline | 54 µs ±1%, baseline |
| six names, each with its own code | `if / elif with function calls` | 65 µs ±14%, 1.35× slower | 45.5 µs ±1%, 1.35× slower | 67.2 µs ±1%, 1.25× slower |
| six names, each with its own code | `HANDLERS[name](value)` | 54.4 µs ±0%, 1.13× slower | 52.4 µs ±12%, 1.55× slower | 55.7 µs ±3%, within noise |
| thirty names | `if / elif` | 124 µs ±1%, baseline | 73.9 µs ±1%, baseline | 128 µs ±1%, baseline |
| thirty names | `TABLE[name]` | 33.6 µs ±3%, 3.68× faster | 27.3 µs ±3%, 2.71× faster | 38.5 µs ±4%, 3.33× faster |
| thirty names, each with its own code | `if / elif with the code` | 125 µs ±1%, baseline | 79.5 µs ±1%, baseline | 132 µs ±1%, baseline |
| thirty names, each with its own code | `HANDLERS[name](value)` | 57.5 µs ±1%, 2.17× faster | 71.9 µs ±1%, 1.11× faster | 61.9 µs ±4%, 2.14× faster |

Each run picks a branch for 1,000 names. Mixed names are in random order, and the runs take fifty different lists in turn.

## Sources

- [The `match` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-match-statement)
