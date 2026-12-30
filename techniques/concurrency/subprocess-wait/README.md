# Set timeouts on child processes without a delay

Through Python 3.14, `Popen.wait(timeout=...)` checked the child in a loop with pauses of up to 50 ms, so the call returned late. Python 3.15 waits for the exit itself. For a child that runs 100 ms, `wait(timeout=60)` returned after 114 ms on 3.14 and 101 ms on 3.15.

```python
subprocess.run(command, timeout=60, check=True)  # as quick as without a timeout, on 3.15
```

It also stopped waking up. While one child ran for two seconds, `wait(timeout=60)` woke the process 43 times on 3.14 and used 3.69 ms of CPU time. On 3.15 it woke up once and used 0.19 ms, against 0.14 ms without a timeout. That is little for one child, and adds up if a supervisor watches hundreds of them.

This applies on Linux with kernel 5.3 or later, on macOS and on the BSDs. If the system call for it fails, for example because a sandbox forbids it, Python goes back to checking in a loop.

## Use it when

- You run many short commands. Add the timeout you may have left out for speed.

## Don't use it when

- You expect a gain for long commands. The delay was never more than about 50 ms.
- You capture output. `communicate()` and `run(capture_output=True)` wait on the pipes, which already worked without this delay.

## Results

CPython 3.14.11, 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | 3.14 | default | free-threaded |
|---|---|---|---|
| `process.wait()` | 101 ms ±0%, baseline | 101 ms ±0%, within noise | 101 ms ±0%, within noise |
| `process.wait(timeout=60)` | 114 ms ±0%, baseline | 101 ms ±0%, 1.12× faster | 101 ms ±0%, 1.12× faster |
| `subprocess.run(..., timeout=60)` | 114 ms ±0%, baseline | 101 ms ±0%, 1.13× faster | 101 ms ±0%, 1.12× faster |

The child is `sleep 0.1`, so anything above 100 ms is overhead. The CPU time and the wake-ups come from [cpu.py](cpu.py), which waits for `sleep 2` and prints the median of five runs.

## Sources

- [What's New in Python 3.15: `subprocess`](https://docs.python.org/3.15/whatsnew/3.15.html#subprocess)
