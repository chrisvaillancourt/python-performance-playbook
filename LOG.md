Fri Jan  1 06:22:18 UTC 2027

Times are the median (and minimum) of several runs of the whole program on data/, including `uv run`.

- Original: 1540 ms (1534).
- New structure, written in one go: events as tuples with integer times; 4 processes parse the events, measure distances and send the result with marshal; warehouses are tried from the nearest on, and the search ends when no other can be cheaper; rounding only for nearly equal costs; waiting orders indexed by product; only light imports; no garbage collection; no cleanup at the end. 1540 -> 363 ms (343). Kept.
- PYTHON_JIT=1 and PYTHON_PYMALLOC_HUGEPAGES=1: 360 -> 357 and 351 ms, within the noise. Not kept.
- Simulate while parsing: 3 processes parse small parts in turn, the main process simulates what has arrived, and starts again if an event turns out to come too late. With marshal.load from the pipe: 363 -> 509 ms, as it reads in tiny pieces. Not kept.
- The same with the size before each message, marshal.loads and a 1 MB pipe buffer: 363 -> 266 ms (259). Kept.
- Ship with one loop over the lines instead of two; total of each hour with bisect, sum and map. Another process describes the warehouses after the simulation: 266 -> 280 ms, because both processes copy the memory pages they touch. Not kept.
- The same without the other process: 266 -> 253 ms (249). Kept.
