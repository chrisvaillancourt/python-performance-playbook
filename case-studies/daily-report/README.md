# Case study: does the guide make a real program faster?

[report.py](report.py) turns a day of web server logs, a customer list and orders into a Markdown report. It has 300 lines and nothing obviously wrong with it: dataclasses, one regular expression, `Decimal` for money, small functions with tests. For 200,000 log lines and 30,000 orders it took 1.58 s.

Following [the guide](../../GUIDE.md) step by step brought it to 0.71 s, or 2.24× faster, with the same output. No single step gave more than 1.24×. A coding agent that had only the guide, the program and its tests got to 4.13×. Another agent without the guide got to 5.98×. So in this one comparison the guide didn't help. What it lacked was an order of attack. It has one now, but whether that helps wasn't tested again.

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
- **`heapq.nsmallest` gave the most**, but 1.24× is far from the 8.44× in the guide. It made one step several times faster, and that step was a fifth of the time.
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

`measure_steps.py` times them too. That is one run of each agent, so it says nothing about the average. But it doesn't support the claim that the guide makes an agent better at this.

Both found the same first steps, with or without being told: the garbage collector, one JSON decoder, counting by hour, `slots`, `csv.reader`, `heapq`. Both tried the JIT and lazy imports and dropped them. The difference may have come from the order:

- **Without the guide**, the agent changed the shape of the program in its sixth step. It read the log in blocks of 1 MB and worked on whole columns, without an object for each line: 1.31 s became 0.73 s. In the ninth step it moved the log to three processes. Most of the other steps made sure that no process waits for another: plain processes in place of a pool, which start faster, and counting the sessions in the workers.
- **With the guide**, the agent went through rows of its tables first, among them a set for four paths and a cache, which gained nothing. It came to columns in its ninth step, but for a quarter of the log at a time and not in blocks, and to processes in its thirteenth.

Other findings of theirs:

- Skipping orders that aren't paid with `'"paid"' in line`, before the JSON is parsed: 0.29 s became 0.27 s.
- Both chose `fork`. For one of them it saved 0.1 s against the default `forkserver`.
- Sending arrays back from the workers in place of tuples with datetimes: 0.55 s became 0.49 s.
- Threads on the free-threaded build lost to processes on the default one, 0.45 s against 0.36 s.

The numbers in these lists come from the agents' own logs. The price of both versions is a program that is harder to change. For a report that runs once a day, the version without processes is enough.

## What changed in the guide

The first row follows from the comparison. The others come from the agent with the guide, which was asked what had misled it and what was missing. They were checked and led to changes:

| What went wrong | What the guide says now |
|---|---|
| It lists single tips and doesn't say which ones to try first | A section on the order of work: drop work, change the shape of the data, split it over processes, and only then the tables |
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
