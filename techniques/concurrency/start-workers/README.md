# Know what it costs to start workers

Starting four processes the default way took 102 ms in a program with heavy imports, giving them one tiny task each and stopping them included. `fork`, the default on Linux until 3.13, needed 13.9 ms. `spawn` took 152 ms, `InterpreterPoolExecutor` 110 ms, and four threads less than one millisecond.

Two things bring the default down. Imports that the tasks don't use should be [lazy](../../startup/lazy-imports/README.md): then it took 71.1 ms. And a second pool in the same program took only 19.9 ms, because the helper process is there already.

| Start method | What a new worker does | Default on |
|---|---|---|
| `forkserver` | Is copied from a helper process, which has imported your main module once | Linux and other POSIX systems, except macOS, since 3.14 |
| `spawn` | Starts Python and imports your main module again | Windows, macOS |
| `fork` | Is a copy of your program, with everything in memory | Nothing any more |

```python
lazy import pandas  # loaded only in the workers that use it

context = multiprocessing.get_context("forkserver")
context.set_forkserver_preload(["__main__", "pandas"])  # before the first worker starts
pool = ProcessPoolExecutor(mp_context=context)
```

**Preloading** can help in one case only: the tasks need a module that the main script doesn't import right away. With a lazy import that all four tasks used, it brought the start from 119 to 103 ms on the default build, and from 134 to 116 ms in another run. On the free-threaded build it was 149 to 112 ms and 173 to 163 ms. So the gain is small, and hard to tell from the noise. The helper process imports the main module by itself, so modules imported at its top are shared already, and preloading them again changed nothing. Preloading a module that no task uses made the start slower, 108 ms against 71.1 ms. Call `set_forkserver_preload` before the first worker starts, because it does nothing afterwards. Don't preload a module that starts threads when it is imported.

**`spawn` and interpreters** import everything again in every worker, and in every new pool. A second pool took them as long as the first one.

## Use it when

- A short program starts a pool, and the start takes a good part of its time.
- Workers are replaced often, with `max_tasks_per_child=`. Pass `mp_context=multiprocessing.get_context("forkserver")` along with it. Without a context, this option switches to `spawn`, the slowest one.

## Don't use it when

- The pool lives as long as the program. Then the start happens once, and [the size of the tasks](../worker-pools/README.md) matters more.
- You think of going back to `fork` for its speed. Forking a program that has threads can deadlock the child. Python's warning about it is a `DeprecationWarning`, which most programs never show. In a short script without any threads it is an option: `ProcessPoolExecutor(mp_context=multiprocessing.get_context("fork"))`. The [case study](../../../case-studies/daily-report/README.md) gained 0.1 s that way.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| import at the top, tasks use it | `fork` | 13.9 ms ±7%, baseline | 19.7 ms ±4%, baseline |
| import at the top, tasks use it | `forkserver, the default` | 102 ms ±10%, 7.31× slower | 123 ms ±11%, 6.25× slower |
| import at the top, tasks use it | `forkserver with a preload of heavy.py` | 100 ms ±11%, 7.21× slower | 121 ms ±11%, 6.13× slower |
| import at the top, tasks use it | `spawn` | 152 ms ±10%, 10.88× slower | 189 ms ±12%, 9.58× slower |
| import at the top, tasks use it | `InterpreterPoolExecutor` | 110 ms ±13%, 7.88× slower | 178 ms ±8%, 9.03× slower |
| import at the top, tasks use it | `ThreadPoolExecutor` | 932 µs ±12%, 14.95× faster | 1.28 ms ±11%, 15.35× faster |
| lazy import, tasks use it | `fork` | 63.7 ms ±6%, baseline | 85 ms ±16%, baseline |
| lazy import, tasks use it | `forkserver, the default` | 119 ms ±9%, 1.87× slower | 149 ms ±16%, 1.75× slower |
| lazy import, tasks use it | `forkserver with a preload of heavy.py` | 103 ms ±10%, 1.62× slower | 112 ms ±8%, 1.32× slower |
| lazy import, tasks use it | `spawn` | 134 ms ±10%, 2.10× slower | 150 ms ±10%, 1.76× slower |
| lazy import, tasks use it | `InterpreterPoolExecutor` | 112 ms ±15%, 1.76× slower | 170 ms ±11%, 2.00× slower |
| lazy import, tasks use it | `ThreadPoolExecutor` | 38.9 ms ±19%, 1.64× faster | 46.2 ms ±3%, 1.84× faster |
| lazy import, tasks don't use it | `fork` | 13.7 ms ±7%, baseline | 16 ms ±4%, baseline |
| lazy import, tasks don't use it | `forkserver, the default` | 71.1 ms ±10%, 5.18× slower | 72.4 ms ±6%, 4.53× slower |
| lazy import, tasks don't use it | `forkserver with a preload of heavy.py` | 108 ms ±13%, 7.86× slower | 112 ms ±7%, 7.00× slower |
| lazy import, tasks don't use it | `spawn` | 93 ms ±10%, 6.77× slower | 101 ms ±8%, 6.34× slower |
| lazy import, tasks don't use it | `InterpreterPoolExecutor` | 46 ms ±14%, 3.34× slower | 83.3 ms ±5%, 5.21× slower |
| lazy import, tasks don't use it | `ThreadPoolExecutor` | 824 µs ±10%, 16.69× faster | 1.13 ms ±11%, 14.16× faster |
| second pool, import at the top | `fork` | 7.16 ms ±10%, baseline | 7.82 ms ±6%, baseline |
| second pool, import at the top | `forkserver, the default` | 19.9 ms ±11%, 2.78× slower | 17.8 ms ±12%, 2.28× slower |
| second pool, import at the top | `forkserver with a preload of heavy.py` | 20.4 ms ±14%, 2.86× slower | 16.6 ms ±11%, 2.12× slower |
| second pool, import at the top | `spawn` | 135 ms ±7%, 18.88× slower | 136 ms ±17%, 17.41× slower |
| second pool, import at the top | `InterpreterPoolExecutor` | 109 ms ±13%, 15.17× slower | 181 ms ±7%, 23.13× slower |
| second pool, import at the top | `ThreadPoolExecutor` | 568 µs ±14%, 12.61× faster | 635 µs ±12%, 12.31× faster |

Each measurement runs [app.py](app.py) in a new process. It times its own pool of four workers, from creating it to the end of the `with` block, without the start of the program. [heavy.py](heavy.py) stands for the imports of a real program. It loads 165 modules in about 57 ms. Two other runs gave the same picture, with 106 and 118 ms for the default, 71.4 and 78.5 ms with a lazy import, and 20.8 and 23.1 ms for the second pool. About half of the timings vary by more than 10%. [who_works.py](who_works.py) counts how many workers get one of the four tasks: nearly always all four processes or interpreters, but often only one or two of the threads, because they start so fast.

## Sources

- [`multiprocessing`: contexts and start methods](https://docs.python.org/3.15/library/multiprocessing.html#contexts-and-start-methods)
- [`set_forkserver_preload`](https://docs.python.org/3.15/library/multiprocessing.html#multiprocessing.set_forkserver_preload)
- [`InterpreterPoolExecutor`](https://docs.python.org/3.15/library/concurrent.futures.html#interpreterpoolexecutor)
