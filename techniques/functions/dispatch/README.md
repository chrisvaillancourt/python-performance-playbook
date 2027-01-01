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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 26 of 51 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| six names, always the first | `if / elif` | 26.5 µs ±22%, baseline | 16.4 µs ±6%, baseline | 25.9 µs ±0%, baseline |
| six names, always the first | `TABLE[name]` | 26.9 µs ±3%, within noise | 21 µs ±2%, 1.28× slower | 29.7 µs ±4%, 1.15× slower |
| six names, always the last | `if / elif` | 49.3 µs ±3%, baseline | 25.6 µs ±9%, baseline | 52 µs ±1%, baseline |
| six names, always the last | `TABLE[name]` | 32.6 µs ±8%, 1.52× faster | 24.8 µs ±11%, within noise | 34.1 µs ±13%, 1.53× faster |
| six names, mixed | `if / elif` | 51.9 µs ±1%, baseline | 39.5 µs ±13%, baseline | 55.7 µs ±1%, baseline |
| six names, mixed | `match` | 57.3 µs ±8%, 1.10× slower | 39.9 µs ±1%, within noise | 60.4 µs ±4%, 1.08× slower |
| six names, mixed | `TABLE[name]` | 32.8 µs ±5%, 1.58× faster | 26.9 µs ±15%, 1.47× faster | 35.7 µs ±17%, 1.56× faster |
| six names, mixed | `TABLE.get(name, 0)` | 41.4 µs ±10%, 1.25× faster | 32.6 µs ±11%, within noise | 40.9 µs ±5%, 1.36× faster |
| six names, cut out of a line | `if / elif` | 87.1 µs ±14%, baseline | 71.2 µs ±11%, baseline | 93.3 µs ±1%, baseline |
| six names, cut out of a line | `TABLE[name]` | 79.5 µs ±17%, within noise | 66 µs ±10%, within noise | 87.1 µs ±28%, within noise |
| six names, each with its own code | `if / elif with the code` | 57.8 µs ±8%, baseline | 43.9 µs ±9%, baseline | 59.6 µs ±1%, baseline |
| six names, each with its own code | `if / elif with function calls` | 69.3 µs ±4%, 1.20× slower | 53.8 µs ±11%, within noise | 77.1 µs ±21%, 1.29× slower |
| six names, each with its own code | `HANDLERS[name](value)` | 55.6 µs ±3%, within noise | 66.2 µs ±24%, 1.51× slower | 60.3 µs ±21%, within noise |
| thirty names | `if / elif` | 143 µs ±17%, baseline | 86.7 µs ±4%, baseline | 142 µs ±14%, baseline |
| thirty names | `TABLE[name]` | 40 µs ±23%, 3.58× faster | 33.2 µs ±27%, 2.61× faster | 42.6 µs ±30%, 3.34× faster |
| thirty names, each with its own code | `if / elif with the code` | 138 µs ±7%, baseline | 98.4 µs ±12%, baseline | 152 µs ±21%, baseline |
| thirty names, each with its own code | `HANDLERS[name](value)` | 61.8 µs ±12%, 2.24× faster | 90.2 µs ±24%, within noise | 64.6 µs ±9%, 2.36× faster |

Each run picks a branch for 1,000 names. Mixed names are in random order, and the runs take fifty different lists in turn.

## Sources

- [The `match` statement](https://docs.python.org/3.15/reference/compound_stmts.html#the-match-statement)
