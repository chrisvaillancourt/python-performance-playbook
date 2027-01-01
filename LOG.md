Fri Jan  1 06:22:18 UTC 2027

Times are the median (and minimum) of several runs of the whole program on data/, including `uv run`.

- Original: 1540 ms (1534).
- New structure, written in one go: events as tuples with integer times; 4 processes parse the events, measure distances and send the result with marshal; warehouses are tried from the nearest on, and the search ends when no other can be cheaper; rounding only for nearly equal costs; waiting orders indexed by product; only light imports; no garbage collection; no cleanup at the end. 1540 -> 363 ms (343). Kept.
