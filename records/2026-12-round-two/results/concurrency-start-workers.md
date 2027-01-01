# concurrency/start-workers

## Finished 2026-12-30 08:52 UTC. This is the table in the note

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

## Finished 2026-12-30 12:23 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| import at the top, tasks use it | `fork` | 14.1 ms ±5%, baseline |
| import at the top, tasks use it | `forkserver, the default` | 106 ms ±8%, 7.49× slower |
| import at the top, tasks use it | `forkserver with a preload of heavy.py` | 110 ms ±14%, 7.79× slower |
| import at the top, tasks use it | `spawn` | 164 ms ±7%, 11.61× slower |
| import at the top, tasks use it | `InterpreterPoolExecutor` | 119 ms ±13%, 8.46× slower |
| import at the top, tasks use it | `ThreadPoolExecutor` | 1.04 ms ±11%, 13.63× faster |
| lazy import, tasks use it | `fork` | 70.9 ms ±11%, baseline |
| lazy import, tasks use it | `forkserver, the default` | 125 ms ±13%, 1.76× slower |
| lazy import, tasks use it | `forkserver with a preload of heavy.py` | 110 ms ±13%, 1.55× slower |
| lazy import, tasks use it | `spawn` | 154 ms ±12%, 2.17× slower |
| lazy import, tasks use it | `InterpreterPoolExecutor` | 113 ms ±11%, 1.59× slower |
| lazy import, tasks use it | `ThreadPoolExecutor` | 37 ms ±9%, 1.92× faster |
| lazy import, tasks don't use it | `fork` | 13.2 ms ±4%, baseline |
| lazy import, tasks don't use it | `forkserver, the default` | 71.4 ms ±10%, 5.42× slower |
| lazy import, tasks don't use it | `forkserver with a preload of heavy.py` | 107 ms ±13%, 8.11× slower |
| lazy import, tasks don't use it | `spawn` | 95.9 ms ±7%, 7.28× slower |
| lazy import, tasks don't use it | `InterpreterPoolExecutor` | 59.4 ms ±19%, 4.51× slower |
| lazy import, tasks don't use it | `ThreadPoolExecutor` | 962 µs ±13%, 13.69× faster |
| second pool, import at the top | `fork` | 7.19 ms ±5%, baseline |
| second pool, import at the top | `forkserver, the default` | 20.8 ms ±13%, 2.89× slower |
| second pool, import at the top | `forkserver with a preload of heavy.py` | 22.6 ms ±11%, 3.14× slower |
| second pool, import at the top | `spawn` | 150 ms ±13%, 20.83× slower |
| second pool, import at the top | `InterpreterPoolExecutor` | 122 ms ±8%, 16.90× slower |
| second pool, import at the top | `ThreadPoolExecutor` | 584 µs ±20%, 12.33× faster |
