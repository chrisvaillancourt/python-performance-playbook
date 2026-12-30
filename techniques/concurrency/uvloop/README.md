# Consider uvloop for a server with many small messages

uvloop replaces the event loop of `asyncio` with one written in Cython on top of libuv. On 3.15 it saved less than its reputation promises. An echo server with 200 connections needed 1.25× less CPU time with streams and 1.29× less with a `Protocol`. Starting 10,000 tasks that yield once was 1.42× faster, and 10,000 sleeping tasks 1.58×. As soon as each message was parsed and answered with a little JSON, the difference was within noise.

```python
import uvloop

uvloop.run(main())  # in place of asyncio.run(main())
```

The operating system does a good part of the work, and that part stays the same. In one check by hand, about 30 ms of the 42 ms for 10,000 echoes with a `Protocol` were spent in the kernel. uvloop can only make the rest faster.

## Use it when

- A server or proxy handles many small messages, and a profile shows the time in `asyncio` itself.

## Don't use it when

- Your handlers do most of the work. About 11 µs of work for each message were enough to hide the gain here.
- The program starts many tasks that hardly touch the network. Try [eager tasks](../eager-tasks/README.md) first.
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

## Sources

- [uvloop](https://github.com/MagicStack/uvloop), whose README says that it "makes asyncio 2-4x faster". Its own chart shows echo servers, but doesn't say which Python version
- [`asyncio.Runner(loop_factory=)`](https://docs.python.org/3.15/library/asyncio-runner.html#asyncio.Runner)
