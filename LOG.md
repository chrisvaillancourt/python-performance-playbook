Fri Jan  1 06:22:28 UTC 2027

Times are the median of 15 runs of the whole program on data/, started without uv.

- Rewrote the program: 4 processes parse the events (with the C scanner of json) and calculate the distances, send back tuples with marshal, integers as times, named tuples in place of dataclasses, warehouses are tried from the nearest one and the search stops early, waiting orders are indexed by product, no gc, `os._exit` at the end: 1500 -> 384 ms, kept
- Ran it with `PYTHON_JIT=1`: 393 -> 423 ms, not kept
- Wrote out the distance formula, sent the products of an order as shared pairs in place of a dict, sorted with itemgetter: 384 -> 404 ms, within noise, kept because the next change builds on it
- The main process replays the events while three others parse small blocks. It holds back the last 30 minutes, and starts again with everything sorted if an event comes even later: 404 -> 242 ms, kept
- 4 parsers in place of 3: 242 -> 296 ms, and blocks of 150, 600 kB in place of 300 kB: 247 ms, not kept
- No import of json and contextlib, and the sums of each warehouse are kept while it ships: 242 -> 236 ms, kept
- Fewer calls for each line of an order, and whole numbers for the durations and hours in the report: 232 -> 227 ms (with `-I -S`), kept
- Wrote `ship` out inside `ship_from_best` to save a call: 131 -> 130 ms for the replay alone, within noise, not kept
- An order that must wait is compared with all warehouses in one loop, and only those with the most units get a cost: 141 -> 132 ms for the replay alone, kept
- Blocks of 100, 150, 200 and 450 kB again, and 15 minutes held back in place of 30: 226 -> 224 to 227 ms, within noise, not kept
- `PYTHON_JIT=1` and `PYTHONMALLOC=mimalloc` again: 225 -> 223 and 226 ms, within noise, not kept
- The options `-I -S`, which skip the import of site: 225 -> 223 ms, kept in RUN.txt
- Final check, taking turns with the original: 1543 -> 226 ms. The output is the same on data/ and on 29 other inputs (other seeds and sizes, scarce stock, shuffled, empty, `\r` line breaks)
