# Know which objects threads can share

On the free-threaded build, four threads that read the same objects can be much slower than one thread. Taking the same floats out of one list took four threads 8.31× as long as one, for the same total work. Adding a global float took them 5.41× as long, and calling a function from a shared dict 5.17×. The default build doesn't have this problem, because only one thread runs at a time.

The reason is the reference count. Taking an object out of a list adds a reference to it, and threads that do this to the same object fight over the memory that holds the count. Whether an object is counted depends on what it is and on how you reach it. This table shows how much four threads get done against one. 4.0 is perfect, and below 1.0 four threads do less than one:

| The object | `items[0]`, a list | `d[key]` | `items[0]`, a tuple | `self.value` | `module.value` | global | closure | local |
|---|---|---|---|---|---|---|---|---|
| `None`, `True`, integers up to 1,024 | 4.0 | 4.0 | 4.0 | 4.0 | 4.0 | 3.7 | 3.9 | 3.9 |
| larger `int` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 4.0 |
| `float` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 |
| `str` made at run time | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 |
| tuple of plain values | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | 3.7 |
| `list`, `dict` | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 | 3.7 | 0.2 | 3.8 |
| instance | 0.2 | 0.2 | 0.2 | 0.2 | 4.0 | 3.7 | 0.2 | 3.9 |
| enum member | 0.2 | 0.2 | 0.2 | 0.2 | 2.4 | 3.9 | 0.2 | 3.9 |
| function, class, module | 0.2 | 0.2 | 4.0 | 4.0 | 4.0 | 3.8 | 3.7 | 3.8 |
| function made in a function | 0.2 | 0.2 | 0.2 | 0.2 | 3.9 | 3.5 | 0.2 | 3.8 |

- **Plain values are the trap.** Large integers, floats and strings that were made at run time are counted everywhere except in local variables. Numbers and strings written in the source code are safe, and so are `None`, `True` and integers up to 1,024. A tuple or `frozenset` of plain values behaves like a plain value.
- **A list or a dict counts everything it hands out**, even functions. So a shared `HANDLERS[name](x)` doesn't scale, while `if name == "start": start(x)` does.
- **A dict or set also counts its keys.** To compare a key with yours, it takes a reference to its own. `sys.intern` prevents that, because interned strings are never counted.
- **Local variables are always safe.** Reading one doesn't count anything.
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

1. **Copy the value to a local variable** before the loop. For the global float, that turned 5.41× slower than one thread into 2.47× faster.
2. **Intern the keys** of a dict or set that threads share. Looking up names went from 3.35× slower to 2.95× faster, and even one thread was 1.14× faster. Data from `json.loads` or a file has no interned keys. On this build an interned string is never freed, so don't do this to millions of keys that come and go.
3. **Replace a table of handlers** with `if`/`elif` on function names, or with a tuple of functions. Both were about 3.3× faster than one thread.
4. **Let each thread make its own objects.** They are also cheaper to read: a thread that reads instances made by another one took 1.32× as long as the thread that made them, even with nobody else around.
5. **`PyUnstable_SetImmortal`** (3.15) is a function of the C API that turns off counting for one object, which is then never freed. Through `ctypes` it made shared instances 1.80× faster to read than with one thread. It refuses functions, strings and anything that has more than one reference. Treat it as a last resort.

`frozenset` instead of `set` also avoids counting the keys, as long as you reach it through a local variable. On the default build, looking up names in it was 1.53× slower than in a `set`.

## Use it when

- Threads run in parallel on the free-threaded build and are slower than you expect.
- You design data that all threads read, such as settings, a cache or a table of handlers.

## Don't use it when

- The program runs on the default build. Its threads take turns, so there is nothing to fight over.
- The threads do real work between two reads. The loops here do little else but read, so they show the worst case.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | free-threaded |
|---|---|---|---|
| read floats from a list | `1 thread` | 11.4 ms ±2%, baseline | 14.8 ms ±3%, baseline |
| read floats from a list | `4 threads, the same objects` | 12.5 ms ±3%, 1.10× slower | 123 ms ±16%, 8.31× slower |
| read floats from a list | `4 threads, each makes its own` | 12.5 ms ±3%, 1.10× slower | 5.22 ms ±16%, 2.83× faster |
| read strings from a list | `1 thread` | 11.8 ms ±11%, baseline | 14.9 ms ±3%, baseline |
| read strings from a list | `4 threads, the same objects` | 12.5 ms ±2%, within noise | 135 ms ±17%, 9.06× slower |
| read strings from a list | `4 threads, each makes its own` | 12.9 ms ±5%, within noise | 5.15 ms ±18%, 2.89× faster |
| read instances from a list | `1 thread` | 11.5 ms ±6%, baseline | 14.6 ms ±0%, baseline |
| read instances from a list | `4 threads, the same objects` | 12.7 ms ±4%, 1.10× slower | 147 ms ±10%, 10.06× slower |
| read instances from a list | `4 threads, each makes its own` | 12.6 ms ±4%, within noise | 4.74 ms ±15%, 3.09× faster |
| read instances from a list | `4 threads, PyUnstable_SetImmortal` | 11.4 ms ±4%, within noise | 8.14 ms ±4%, 1.80× faster |
| call a handler | `1 thread, HANDLERS[name](x)` | 5.25 ms ±1%, baseline | 5.72 ms ±1%, baseline |
| call a handler | `4 threads, HANDLERS[name](x)` | 5.96 ms ±2%, 1.14× slower | 29.6 ms ±11%, 5.17× slower |
| call a handler | `4 threads, a tuple of functions` | 5.47 ms ±2%, 1.04× slower | 1.73 ms ±11%, 3.30× faster |
| call a handler | `4 threads, if name == ...` | 5.74 ms ±2%, 1.09× slower | 1.73 ms ±5%, 3.31× faster |
| look up a name in a dict | `1 thread` | 2.83 ms ±3%, baseline | 3.96 ms ±5%, baseline |
| look up a name in a dict | `4 threads` | 3.73 ms ±8%, 1.32× slower | 13.3 ms ±8%, 3.35× slower |
| look up a name in a dict | `1 thread, keys interned` | 2.82 ms ±4%, within noise | 3.47 ms ±4%, 1.14× faster |
| look up a name in a dict | `4 threads, keys interned` | 3.56 ms ±4%, 1.26× slower | 1.34 ms ±5%, 2.95× faster |
| find a name in a set | `1 thread` | 2.78 ms ±24%, baseline | 4.23 ms ±3%, baseline |
| find a name in a set | `4 threads` | 3.15 ms ±3%, within noise | 11.7 ms ±10%, 2.78× slower |
| find a name in a set | `4 threads, names interned` | 3.11 ms ±2%, within noise | 2.09 ms ±19%, 2.02× faster |
| find a name in a set | `4 threads, frozenset` | 4.26 ms ±3%, 1.53× slower | 1.95 ms ±20%, 2.17× faster |
| settings from json.loads | `1 thread, SETTINGS["limit"]` | 3.18 ms ±0%, baseline | 4.01 ms ±1%, baseline |
| settings from json.loads | `4 threads, SETTINGS["limit"]` | 3.81 ms ±4%, 1.20× slower | 12.3 ms ±8%, 3.08× slower |
| settings from json.loads | `4 threads, keys interned` | 3.47 ms ±4%, 1.09× slower | 1.85 ms ±12%, 2.17× faster |
| add a global float | `1 thread` | 3.18 ms ±17%, baseline | 3.5 ms ±1%, baseline |
| add a global float | `4 threads` | 3.8 ms ±4%, within noise | 18.9 ms ±11%, 5.41× slower |
| add a global float | `4 threads, copied to a local first` | 3.35 ms ±4%, within noise | 1.41 ms ±12%, 2.47× faster |
| add up 1,000 instances | `1 thread, which made them` | 2.64 ms ±2%, baseline | 3.25 ms ±13%, baseline |
| add up 1,000 instances | `1 thread, made by another` | 2.66 ms ±4%, within noise | 4.3 ms ±1%, 1.32× slower |
| add up 1,000 instances | `4 threads, a quarter each` | 3.39 ms ±4%, 1.28× slower | 1.95 ms ±12%, 1.67× faster |
| add up 1,000 instances | `4 threads, all of them` | 3.37 ms ±4%, 1.28× slower | 3.55 ms ±8%, within noise |

Each variant does 200,000 steps in total. The times include starting the threads. The results of four threads that fight over an object vary a lot: a second run gave 6.66× in place of 8.31× for the floats, and 5.37× in place of 5.41× for the global float.

The table at the top comes from [matrix.py](matrix.py), which does nothing but reads. Every value from 2.4 up means that sharing works, and the differences between them are noise. The JIT isn't part of the free-threaded build, so it isn't measured.

## Sources

- [Free threading: known limitations](https://docs.python.org/3.15/howto/free-threading-python.html#known-limitations), on which objects are immortal
- [PEP 703: reference counting](https://peps.python.org/pep-0703/#reference-counting)
- [`Objects/dictobject.c`](https://github.com/python/cpython/blob/3.15/Objects/dictobject.c), where `compare_unicode_unicode_threadsafe` takes a reference to a stored key unless it is immortal
- [`PyUnstable_SetImmortal`](https://docs.python.org/3.15/c-api/object.html#c.PyUnstable_SetImmortal) in the C API
