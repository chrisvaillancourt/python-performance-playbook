# Consider uvloop for a server with many small messages

uvloop replaces the event loop of `asyncio` with one written in Cython on top of libuv. On 3.15 it saved less than its reputation promises. An echo server with 200 connections needed 13 to 24% less CPU time in three runs, but in two of them the difference was within noise. In the table, streams took 55 ms in place of 68.9 ms for 10,000 messages. Starting 10,000 tasks that yield once was 1.42× faster, and 10,000 sleeping tasks 1.58×. The saving is about 1.4 µs for each message. Once a handler does 12 µs of work with some JSON, that is about 7%, and it was within noise here.

```python
import uvloop

uvloop.run(main())  # in place of asyncio.run(main())
```

The operating system does a good part of the work. In a run of [kernel_time.py](kernel_time.py), with a `Protocol`, 10,000 echoes needed 39 ms in the kernel with either loop. Only the rest got faster, from 21 to 7 ms. With streams it was 48 and 49 ms in the kernel, and 60 against 33 ms outside. The machine was busier than for the table, so compare these numbers only with each other. Calls into the kernel are expensive in a virtual machine like this one. Where they cost less, the gain from uvloop should be larger.

## Use it when

- A server or proxy handles many small messages, and a profile shows the time in `asyncio` itself.

## Don't use it when

- Your handlers do most of the work. uvloop saves a microsecond or two for each message, whatever the handler does.
- The program starts many tasks that hardly touch the network. Try [eager tasks](../eager-tasks/README.md) first. With uvloop 0.24.0, `asyncio.eager_task_factory` does nothing on 3.14 and 3.15, and raises a `TypeError` on 3.13. `create_task(..., eager_start=True)` (3.14) works.
- It must run on Windows, which uvloop doesn't support.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| 10,000 tasks that yield once | `asyncio` | 36.4 ms ±4%, baseline | 44.2 ms ±2%, baseline |
| 10,000 tasks that yield once | `uvloop` | 25.6 ms ±15%, 1.42× faster | 31.7 ms ±13%, 1.40× faster |
| 10,000 tasks that sleep up to 9 ms | `asyncio` | 82 ms ±5%, baseline | 117 ms ±15%, baseline |
| 10,000 tasks that sleep up to 9 ms | `uvloop` | 52 ms ±12%, 1.58× faster | 81.9 ms ±25%, within noise |
| 10,000 echoes, Protocol | `asyncio` | 41.6 ms ±15%, baseline | 51.6 ms ±15%, baseline |
| 10,000 echoes, Protocol | `uvloop` | 32.2 ms ±7%, 1.29× faster | 35.5 ms ±13%, 1.45× faster |
| 10,000 echoes, streams | `asyncio` | 68.9 ms ±9%, baseline | 87.8 ms ±15%, baseline |
| 10,000 echoes, streams | `uvloop` | 55 ms ±7%, 1.25× faster | 69.5 ms ±16%, within noise |
| 10,000 echoes, streams and a JSON handler | `asyncio` | 192 ms ±17%, baseline | 234 ms ±15%, baseline |
| 10,000 echoes, streams and a JSON handler | `uvloop` | 178 ms ±16%, within noise | 216 ms ±15%, within noise |

The times are the CPU time of the server process, so they say how many messages one core can handle. A message has 100 bytes. Two other processes on other CPUs create the load ([clients.py](clients.py)), over the loopback interface of the same machine. A real network, larger messages and TLS aren't measured. uvloop 0.24.0 kept the GIL off on the free-threaded build.

Two other runs on busier machines gave similar or smaller gains: 1.29× and 1.35× for the tasks, 1.47× and 1.45× for the timers, 1.31× and 1.17× for the `Protocol`, and 1.15× twice for streams. In both, the echo servers were within noise, and most timings vary by more than 10% in all three runs. So take the gains as rough.

## Sources

- [uvloop](https://github.com/MagicStack/uvloop), whose README says that it "makes asyncio 2-4x faster". Its own chart shows echo servers, but doesn't say which Python version
- [`asyncio.Runner(loop_factory=)`](https://docs.python.org/3.15/library/asyncio-runner.html#asyncio.Runner)
- [A test](../../../tests/test_claims.py) for the eager task factory
