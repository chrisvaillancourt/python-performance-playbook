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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Build | Variant | Mean ± std dev | Against baseline |
|---|---|---|---|
| default | `logger.debug(f"saved {record}")` | 725 µs ±3% | baseline |
| default | `logger.debug("saved %s", record)` | 66.7 µs ±2% | 10.88× faster |
| default | `logger.debug("saved %s", json.dumps(record))` | 1.33 ms ±2% | 1.83× slower |
| default | `if logger.isEnabledFor(DEBUG): ...` | 34.8 µs ±2% | 20.82× faster |
| default + JIT | `logger.debug(f"saved {record}")` | 709 µs ±2% | baseline |
| default + JIT | `logger.debug("saved %s", record)` | 60.6 µs ±2% | 11.72× faster |
| default + JIT | `logger.debug("saved %s", json.dumps(record))` | 1.21 ms ±2% | 1.70× slower |
| default + JIT | `if logger.isEnabledFor(DEBUG): ...` | 26.6 µs ±1% | 26.71× faster |
| free-threaded | `logger.debug(f"saved {record}")` | 803 µs ±2% | baseline |
| free-threaded | `logger.debug("saved %s", record)` | 70 µs ±2% | 11.47× faster |
| free-threaded | `logger.debug("saved %s", json.dumps(record))` | 1.49 ms ±1% | 1.85× slower |
| free-threaded | `if logger.isEnabledFor(DEBUG): ...` | 37 µs ±8% | 21.67× faster |

## Sources

- [Logging HOWTO: optimization](https://docs.python.org/3.15/howto/logging.html#optimization)
