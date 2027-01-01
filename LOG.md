Fri Jan  1 06:22:28 UTC 2027

Times are the median of 15 runs of the whole program on data/, started without uv.

- Rewrote the program: 4 processes parse the events (with the C scanner of json) and calculate the distances, send back tuples with marshal, integers as times, named tuples in place of dataclasses, warehouses are tried from the nearest one and the search stops early, waiting orders are indexed by product, no gc, `os._exit` at the end: 1500 -> 384 ms, kept
