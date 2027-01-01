# Case study: does the guide make a real program faster?

[report.py](report.py) turns a day of web server logs, a customer list and orders into a Markdown report. It has 300 lines and nothing obviously wrong with it: dataclasses, one regular expression, `Decimal` for money, small functions with tests. For 200,000 log lines and 30,000 orders it took 1.58 s.

Following [the guide](../../GUIDE.md) step by step brought it to 0.71 s, or 2.24× faster, with the same output. No single step gave more than 1.24×. A coding agent that had only the guide, the program and its tests got to 4.13×. Another agent without the guide got to 5.98×. So in this one comparison the guide didn't help. [Why](#two-agents-with-and-without-the-guide) has little to do with the guide, as far as one run can tell.

## The steps

Each row is a patch in [steps](steps), and builds on the ones before it.

| Step | Time | This step | So far |
|---|---|---|---|
| original | 1.58 s ±2% | | |
| 01 `gc.disable()`, because everything stays until the end | 1.39 s ±2% | 1.14× | 1.14× |
| 02 Count by the hour, format each hour once | 1.22 s ±1% | 1.14× | 1.30× |
| 03 `findall` on the whole text, not `match` on each line | 1.17 s ±2% | 1.04× | 1.35× |
| 04 `@dataclass(slots=True)`, not `frozen=True` | 1.08 s ±2% | 1.09× | 1.47× |
| 05 One `JSONDecoder`, not `json.loads(line, parse_float=Decimal)` | 1.03 s ±3% | 1.05× | 1.54× |
| 06 `csv.reader`, not `DictReader` | 1.02 s ±2% | 1.01× | 1.54× |
| 07 Three percentiles from one sort, not `statistics.quantiles` | 1.02 s ±2% | 1.00× | 1.54× |
| 08 `functools.cache` for the endpoint of a path, dropped | 1.07 s ±1% | 0.95× | |
| 09 `heapq.nsmallest` for the top ten | 0.83 s ±2% | 1.24× | 1.91× |
| 10 `pairwise`, `deque`, `attrgetter`, no properties | 0.81 s ±2% | 1.02× | 1.95× |
| 11 Add up while reading, without an object for each request | 0.71 s ±3% | 1.15× | 2.24× |
| 12 Read the orders in a worker process, dropped | 0.61 s ±9% | 1.17× | |

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30. Medians of 7 runs of the whole program from [measure_steps.py](measure_steps.py), including the start of Python. "This step" compares a row with the last one that was kept, and ± is half the distance between the fastest and the slowest run. Steps of 1.05× and less are at the edge of what this can show.

- **Garbage collection was the largest item in the first profile**, at 17%. The program creates hundreds of thousands of objects and keeps them all.
- **`heapq.nsmallest` gave the most**, but 1.24× is far from the 3.95× that the guide gives for records with a `key`. It made one step several times faster, and that step was a fifth of the time.
- **Caching didn't help**, although 56% of the calls found their result in the cache. The function it saves takes less than half a microsecond, and each of the 79,000 different paths adds an entry that has to be made and kept.
- **Three steps did nothing**: `csv.reader`, one sort for all percentiles, and the small loops. Each is right by itself, and none of them was in the hot part.
- **The last step had no row in the guide.** After ten steps, the hottest line was `users[request.user].append(request)`. It does very little, but it touches 178,000 objects all over the memory. Adding up while reading removed them. It also saved some work, such as parsing the time of requests without a user, so not all of the gain comes from [memory](../../techniques/collections/memory-order/README.md).
- **A worker process for the orders** gave another 1.17×. It isn't in the final version, because it saves 0.1 s, needs a second process and slows down small inputs.

## Two agents, with and without the guide

Two fresh agents got [report.py](report.py), its tests and the data, with nearly the same instructions: make it as fast as possible, profile first, one change at a time, log everything, stop after about 20 minutes. One of them also got `GUIDE.md`, without the notes behind its links. It had two more things to do: name the line of the guide behind each change, and report what misled it. This is the result, with all versions taking turns on the same machine:

| Version | Median of 15 runs | Against the original |
|---|---|---|
| original | 1.67 s | |
| the steps above | 0.74 s | 2.26× |
| [with the guide](agents/with_guide.py) | 0.41 s | 4.13× |
| [without the guide](agents/without_guide.py) | 0.28 s | 5.98× |

`measure_steps.py` times them too.

**Why the second one is faster.** Not because of a better structure. Both final programs read the log in several processes, work on whole columns in place of an object for each line, send arrays back, and let the main process read the orders meanwhile. They differ in details. [compare_agents.py](compare_agents.py) takes the ideas that only the faster program has out of it again, one at a time and then all together:

| Program | Time | CPU time of all processes |
|---|---|---|
| without the guide | 0.250 s | 0.66 s |
| the same without: blocks of 1 MB, not the whole part of the log at once | 0.269 s | 0.74 s |
| the same without: skip unpaid orders before parsing them | 0.277 s | 0.70 s |
| the same without: parse all orders in one call, not one for each line | 0.252 s | 0.67 s |
| the same without: skip ignored paths in the pattern | 0.249 s | 0.68 s |
| the same without: three workers beside the main process, not four | 0.274 s | 0.67 s |
| the same without: count sessions in the workers | 0.281 s | 0.65 s |
| the same without: plain processes with pipes, not a pool | 0.269 s | 0.68 s |
| the same without: gc.freeze() before the exit | 0.263 s | 0.68 s |
| the same without all of these | 0.357 s | 0.81 s |
| with the guide | 0.373 s | 0.87 s |

No single idea decides. Each is worth about 0.03 seconds at most, and two of them nothing. Together they make up 0.107 of the 0.123 seconds between the two programs. A second run of the script gave the same picture, with 0.101 of 0.119 seconds. The times are the medians of 11 rounds, on another day and another processor than the table above.

**What this doesn't show.** Why one agent found these details and the other one didn't. It was one run of each, and another run of the same agent can end elsewhere. The agent with the guide also had more to do: to read the guide, to name the line behind each change, and to report what misled it. It tried 28 changes and the other one 20, so it didn't stop early. Earlier, this page said that the order of their steps made the difference. That was a guess, and the finished programs don't support it. [A test with two other programs and twenty agents](../guide-test/README.md) found no measurable difference between agents with and without the guide.

Other findings from their logs:

- Both found the same first steps, with or without being told: the garbage collector, one JSON decoder, counting by hour, `slots`, `csv.reader`, `heapq`. Both tried the JIT and lazy imports and dropped them.
- Both chose `fork`. For one of them it saved 0.1 s against the default `forkserver`.
- Sending arrays back from the workers in place of tuples with datetimes: 0.55 s became 0.49 s.
- Threads on the free-threaded build lost to processes on the default one, 0.45 s against 0.36 s.

The price of both versions is a program that is harder to change. For a report that runs once a day, the version without processes is enough.

## What changed in the guide

The agent with the guide was asked what had misled it and what was missing. These points were checked and led to changes:

| What went wrong | What the guide says now |
|---|---|
| It lists single tips and doesn't say which ones to try first | A section on the order of work. Whether that helps isn't shown yet |
| The better of two numbers for pools belonged to `InterpreterPoolExecutor`, which crashed with `NotShareableError` | Interpreters can't return an instance of a class from the main script |
| Nothing said that starting workers takes a tenth of a second and depends on the start method | A row about [starting workers](../../techniques/concurrency/start-workers/README.md) |
| Nothing said how a program must look before a pool helps | Send back totals or arrays, and let the main process work too |
| `findall` had no exception, and gained nothing while each match still became an object | It has one |
| No line about JSON decoders with options, or about formatting dates in a loop | A row for each |
| No line explained why `groups[key].append(item)` was the hottest line | [Memory order](../../techniques/collections/memory-order/README.md), a new note |
| The profile was lost, because it is printed to the same place as the report | `--flamegraph -o` keeps them apart |
| 5% was too mild a threshold for programs with several processes | Take turns, and compare the CPU time as well |

## Run it

```sh
uv run --no-project -p 3.15+gil measure_steps.py     # about two minutes
python make_data.py data && python report.py data    # or report_fast.py
```
