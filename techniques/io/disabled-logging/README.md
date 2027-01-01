# Let the logger format its messages

A disabled `logger.debug(f"saved {value}")` still builds the text and throws it away. Pass the value as an argument, and the logger formats only the messages it keeps. What you save is turning the value into text: the call was @@ratio: a small dict, value as argument@@ faster for a small dict, @@ratio: an integer, value as argument@@ for an integer and @@ratio: a short string, value as argument@@ for a short string.

```python
logger.debug("saved %s", record)

if logger.isEnabledFor(logging.DEBUG):  # when an argument is costly to compute
    logger.debug("saved %s", json.dumps(record))
```

Arguments are still computed before the call. With a `json.dumps` in the arguments the disabled call was @@ratio: a small dict, json.dumps(value), slower@@ slower than the f-string. The guard takes that away. It was the fastest in every case: @@ratio: a small dict, guard@@ for the dict and @@ratio: a short string, guard@@ for the short string.

## Use it when

- A log call sits in code that runs often, its level is usually off, and it logs more than short strings.

## Don't use it when

- The message is always logged. Formatting then happens either way, and the choice is one of style.
- The call sits in the innermost loop. Even a disabled call took about @@time of "a short string, value as argument" / 1,000, in ns@@ ns. Log a summary after the loop.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 5 of 30 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| a small dict | `logger.debug(f"saved {value}")` | 861 µs ±1%, baseline | 850 µs ±2%, baseline | 1.03 ms ±16%, baseline |
| a small dict | `logger.debug("saved %s", value)` | 67.2 µs ±1%, 12.81× faster | 61.8 µs ±1%, 13.75× faster | 73.3 µs ±3%, 14.02× faster |
| a small dict | `if logger.isEnabledFor(DEBUG): ...` | 36 µs ±0%, 23.89× faster | 27.8 µs ±5%, 30.61× faster | 42.2 µs ±17%, 24.35× faster |
| a small dict | `logger.debug("saved %s", json.dumps(value))` | 1.48 ms ±0%, 1.72× slower | 1.37 ms ±3%, 1.61× slower | 1.68 ms ±6%, 1.64× slower |
| an integer | `logger.debug(f"saved {value}")` | 119 µs ±2%, baseline | 115 µs ±1%, baseline | 140 µs ±25%, baseline |
| an integer | `logger.debug("saved %s", value)` | 68.1 µs ±2%, 1.74× faster | 65.6 µs ±1%, 1.75× faster | 76.1 µs ±3%, 1.84× faster |
| an integer | `if logger.isEnabledFor(DEBUG): ...` | 38.9 µs ±1%, 3.05× faster | 33.9 µs ±4%, 3.38× faster | 42 µs ±1%, 3.32× faster |
| a short string | `logger.debug(f"saved {value}")` | 80.1 µs ±1%, baseline | 74.8 µs ±1%, baseline | 85 µs ±3%, baseline |
| a short string | `logger.debug("saved %s", value)` | 66.2 µs ±4%, 1.21× faster | 60.1 µs ±1%, 1.25× faster | 77.3 µs ±18%, within noise |
| a short string | `if logger.isEnabledFor(DEBUG): ...` | 36 µs ±1%, 2.23× faster | 28.4 µs ±13%, 2.64× faster | 40.3 µs ±5%, 2.11× faster |

## Sources

- [Logging HOWTO: optimization](https://docs.python.org/3.15/howto/logging.html#optimization)
