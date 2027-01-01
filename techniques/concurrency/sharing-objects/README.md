# Know which objects threads can share

On the free-threaded build, four threads that read the same objects can be much slower than one thread. Adding a global float took four threads @@ratio: add a global float, 4 threads@@ as long as one, for the same total work. Reading floats from a shared dict took them @@ratio: read floats from a dict, 4 threads, the same dict@@ as long, and calling functions from one @@ratio: call a handler, 4 threads, HANDLERS[name](x)@@. The default build doesn't have this problem, because only one thread runs at a time.

The reason is the reference count. Taking an object out of a list adds a reference to it, and threads that do this to the same object fight over the memory that holds the count. Whether an object is counted depends on what it is and on how you reach it. This table shows how much four threads get done against one. 4.0 is perfect, and below 1.0 four threads do less than one:

| The object | `items[0]`, a list | `d[key]` | `items[0]`, a tuple | `self.value` | `module.value` | global | closure | local |
|---|---|---|---|---|---|---|---|---|
| `None` | 2.2 | 2.1 | 2.4 | 2.5 | 2.3 | 2.2 | 1.9 | 1.9 |
| `int` up to 1,024 | 2.2 | 1.9 | 2.4 | 2.4 | 2.4 | 2.3 | 2.0 | 1.9 |
| larger `int` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `float` | 0.2 | 0.3 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| `str` made at run time | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 2.0 |
| tuple of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.2 |
| `frozenset` of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.1 | 2.0 |
| `list` | 0.2 | 0.2 | 0.2 | 0.1 | 2.5 | 2.2 | 0.2 | 1.9 |
| `dict` | 0.2 | 0.2 | 0.2 | 0.2 | 2.5 | 2.6 | 0.2 | 2.3 |
| instance | 0.2 | 0.2 | 0.2 | 0.2 | 2.9 | 2.2 | 0.2 | 2.2 |
| enum member | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 2.3 | 0.2 | 2.0 |
| function | 0.2 | 0.2 | 2.6 | 2.6 | 2.5 | 2.2 | 2.4 | 2.6 |
| class | 0.2 | 0.2 | 2.3 | 2.4 | 2.4 | 2.3 | 2.0 | 2.0 |
| module | 0.2 | 0.2 | 4.0 | 3.9 | 2.4 | 2.2 | 3.5 | 3.8 |
| function made in a function | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 | 3.7 | 0.2 | 2.0 |

- **Plain values are the trap.** Large integers, floats and strings that were made at run time are counted everywhere except in local variables. Numbers and strings written in the source code are safe, and so are `None`, `True` and integers up to 1,024. A tuple or `frozenset` of plain values behaves like one of them.
- **A list or a dict counts everything it hands out**, even functions. So a shared `HANDLERS[name](x)` doesn't scale, while `if name == "start": start(x)` does.
- **A dict or set also counts its keys.** To compare a key with yours, it takes a reference to its own. `sys.intern` prevents that, because interned strings are never counted.
- **Local variables are safe to read and to calculate with.** Storing the object in a list, a dict or an attribute counts it again: four threads that appended a shared float to lists of their own got 0.4 times as much done as one, and 2.9 times with a small integer, in a run of [storing.py](storing.py).
- **Globals are safe for lists, dicts, instances and functions.** The interpreter stops counting those when several threads use them through a global name.

## What to do about it

```python
RATE = float(os.environ["RATE"])
SETTINGS = {sys.intern(key): value for key, value in json.loads(text).items()}


def work(rows):
    rate = RATE  # counted once, not once for each row
    limit = SETTINGS["limit"]
    ...
```

In order of preference:

1. **Copy the value to a local variable** before the loop. For the global float, that turned @@ratio: add a global float, 4 threads@@ slower than one thread into @@ratio: add a global float, copied to a local first@@ faster.
2. **Intern the keys** of a dict or set that threads share. Looking up names went from @@ratio: look up a name in a dict, 4 threads@@ slower to @@ratio: look up a name in a dict, keys interned@@ faster. This is enough only if the values are small integers, `None` or constants from the source code. Floats and strings made at run time are counted when they come out of the dict, whatever its keys are (see 4). Data from `json.loads` or a file has no interned keys. On this build an interned string is never freed, so don't do this to millions of keys that come and go.
3. **Replace a table of handlers** with `if`/`elif` on function names, or with a tuple of functions. They were @@ratio: call a handler, if name == ...@@ and @@ratio: call a handler, a tuple of functions@@ faster than one thread that uses the dict. With many handlers, a chain of `if` gets slow, so use the tuple and number the commands. The tuple works only for functions that are defined at the top level of a module. Most decorators return a function made in a function, which is counted in a tuple too.
4. **Let each thread make its own objects**, for example by parsing the file again. For a dict of floats, that was @@ratio: read floats from a dict, json.loads in each@@ faster than one thread. A copy doesn't help: with `copy.deepcopy(rates)` in each thread, four threads were still @@ratio: read floats from a dict, a copy of the dict in each@@ slower than one. `dict(rates)` and `deepcopy` make a new dict that holds the same floats and strings.
5. **`PyUnstable_SetImmortal`** (3.15) is a function of the C API that turns off counting for one object, which is then never freed. It refuses strings and anything that has more than one reference, and refused functions in [storing.py](storing.py). Treat it as a last resort.

`frozenset` instead of `set` also avoids counting the keys, as long as you reach it through a local variable. Four threads took @@time: find a name in a set, frozenset, free-threaded@@ with it and @@time: find a name in a set, set, free-threaded@@ with a `set`. On the default build a `set` was faster: @@time: set, default@@ against @@time: frozenset, default@@.

## Use it when

- Threads run in parallel on the free-threaded build and are slower than you expect.
- You design data that all threads read, such as settings, a cache or a table of handlers.

## Don't use it when

- The program runs on the default build. Its threads take turns, so there is nothing to fight over.
- The threads do real work between two reads. The loops here do little else but read, so they show the worst case.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 7 of 32 timings vary by more than 10%.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| add a global float | `1 thread` | 3.04 ms ±0%, baseline | 3.51 ms ±3%, baseline |
| add a global float | `4 threads` | 3.96 ms ±6%, 1.30× slower | 19.2 ms ±8%, 5.47× slower |
| add a global float | `4 threads, copied to a local first` | 3.34 ms ±3%, 1.10× slower | 1.49 ms ±18%, 2.36× faster |
| read floats from a dict | `1 thread` | 2.94 ms ±2%, baseline | 4.24 ms ±10%, baseline |
| read floats from a dict | `4 threads, the same dict` | 3.66 ms ±3%, 1.24× slower | 18.6 ms ±9%, 4.40× slower |
| read floats from a dict | `4 threads, a copy of the dict in each` | 3.89 ms ±10%, 1.32× slower | 14.1 ms ±20%, 3.34× slower |
| read floats from a dict | `4 threads, json.loads in each` | 3.62 ms ±2%, 1.23× slower | 1.98 ms ±14%, 2.14× faster |
| look up a name in a dict | `1 thread` | 2.8 ms ±1%, baseline | 4.33 ms ±18%, baseline |
| look up a name in a dict | `4 threads` | 3.45 ms ±3%, 1.23× slower | 13.1 ms ±10%, 3.02× slower |
| look up a name in a dict | `4 threads, keys interned` | 3.45 ms ±3%, 1.23× slower | 1.49 ms ±16%, 2.91× faster |
| find a name in a set | `4 threads, set` | 3.21 ms ±5%, baseline | 12.5 ms ±17%, baseline |
| find a name in a set | `4 threads, frozenset` | 4.38 ms ±4%, 1.36× slower | 1.49 ms ±4%, 8.42× faster |
| call a handler | `1 thread, HANDLERS[name](x)` | 5.28 ms ±1%, baseline | 5.78 ms ±1%, baseline |
| call a handler | `4 threads, HANDLERS[name](x)` | 6.01 ms ±1%, 1.14× slower | 20.4 ms ±8%, 3.54× slower |
| call a handler | `4 threads, a tuple of functions` | 5.19 ms ±3%, within noise | 1.62 ms ±6%, 3.56× faster |
| call a handler | `4 threads, if name == ...` | 4.86 ms ±2%, 1.09× faster | 1.56 ms ±2%, 3.70× faster |

Each variant does 200,000 steps in total. The times include starting the threads. The results of four threads that fight over an object vary a lot.

The table at the top comes from [matrix.py](matrix.py), which does nothing but reads. Every value from 1.9 up means that sharing works. The differences between those are noise, because other virtual machines use the same processor. An earlier run had 3.5 to 4.0 in nearly all of these places, and 0.2 in the same places as here. The JIT isn't part of the free-threaded build, so it isn't measured.

## Sources

- [Free threading: known limitations](https://docs.python.org/3.15/howto/free-threading-python.html#known-limitations), on which objects are immortal
- [PEP 703: reference counting](https://peps.python.org/pep-0703/#reference-counting)
- [`Objects/dictobject.c`](https://github.com/python/cpython/blob/3.15/Objects/dictobject.c), where `compare_unicode_unicode_threadsafe` takes a reference to a stored key unless it is immortal
- [`PyUnstable_SetImmortal`](https://docs.python.org/3.15/c-api/object.html#c.PyUnstable_SetImmortal) in the C API
