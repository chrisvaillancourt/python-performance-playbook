Fri Jan  1 06:22:23 UTC 2027

Times are the median of 10 runs of the whole program, with `uv run`. The original took 1.467 s.

| Change | Why | Before | After | Kept |
|---|---|---|---|---|
| Rewrite: four forked processes parse and compute distances, and send columns with `marshal`; named tuples in place of dataclasses; warehouses tried from the nearest, stopping when no other can win; waiting orders indexed by product; no slow imports; GC off and `os._exit` at the end | The profile: simulation 1.0 s, parsing 0.3 s, report 0.08 s, imports 0.02 s | 1.467 | 0.465 | yes |
| Integer microseconds in the simulation, arrival and delay computed only where they are read, interned product names, hours summed by slices found with `bisect` | `datetime` arithmetic and the report showed up in the profile | 0.465 | 0.414 | yes |
| `PYTHON_JIT=1`, `PYTHON_PYMALLOC_HUGEPAGES=1`, `PYTHONMALLOC=mimalloc`, `-I -S` | Cheap to try | 0.465 | 0.448, 0.462, 0.455, 0.453 | not yet: within noise |
| The simulation starts while three other processes still parse parts of 700 kB. It guesses that later parts hold nothing older than the newest part, and starts again if that was wrong | The main process waited 0.1 s for the parsers | 0.414 | 0.315 | yes, with 3 parsers. 4 took 0.350, and the first version 0.397, because pipes stayed open in the other processes |
| Parts of 400 kB in place of 700 kB | The first events arrive earlier | 0.315 | 0.299 | yes; 250 kB took 0.299 too |
| `PYTHON_JIT=1` once more | The simulation is now the longest part | 0.301 | 0.298 | no: noise |
| `round` of the cost only for close calls, units moved counted in the warehouse instead of over all movements | `round(x, 3)` goes through a decimal text; the report read 110,000 movements twice | 0.318 (the machine was slower) | 0.289 | yes |
| The plan of an order is a field of its named tuple, not an attribute; stock read with `get` | 50,000 attribute dictionaries less | 0.289 | 0.272 | yes |
| The parsers start before stock.csv is read; no import of `signal`; customer names interned | They were idle while the main process read the stock | 0.273 | 0.258 | yes. Parts of 250 kB: 0.260, no |
| Options `-I -S` in RUN.txt | `site` is not needed | see above | about -3 ms | yes |
| Small things: fewer attribute reads and unpackings in `ship` and `handle`, `os.read` of a whole pipe at once | Called 50,000 times | 0.263 | 0.262 | no: noise |
| `PYTHONMALLOC=malloc` with `GLIBC_TUNABLES` for huge pages | Fewer page faults (1,500, not 8,000) | | | no: the CPU time stayed the same |
| Distances sent as packed doubles, unpacked one by one | 400,000 floats less to make | 0.263 | 0.265 | no |
| First parts of 100 kB, then 400 kB; or 100, 200, then 400 kB | The simulation waited 15 ms for the first parts | 0.264 | 0.265 to 0.270 | no: it waited later instead |
| `distance_km` without unpacking and `map` | The parsers spend a third of their time on routes, which take 3.1 µs in place of 4.0 | 0.262 and 0.271 | 0.262 and 0.261 | yes |
| Four parsers again | The simulation is faster now | 0.265 | 0.303 | no: five busy processes on four CPUs |

Final check, with nothing else on the machine: the original took 1.430 s and the final program 0.265 s (medians of 5 and 15 runs).
