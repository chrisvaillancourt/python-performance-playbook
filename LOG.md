Fri Jan  1 06:22:41 UTC 2027

Times are the median of whole runs on data/ including `uv run`, in seconds. One line per change.

- Rewrite: three forked processes parse blocks of events (C JSON scanner, distances ranked per customer, results sent with marshal) while the main process already simulates; integer microseconds, tuples as records, waiting orders indexed by product, best warehouse searched from the nearest outwards, rounding only for near ties, no slow imports. Before 1.571, after 0.287. Kept.
- Options and variables of Python (`-S`, `-I`, PYTHON_JIT=1, PYTHONMALLOC=mimalloc/malloc): `-S` 0.287 -> 0.281 (the JIT made no difference, mimalloc no gain, malloc 0.335). Only `-S` is kept, in RUN.txt.
- Python 3.15t with three parser threads and queues instead of processes and marshal, as nothing has to be copied: before 0.283, after 0.346, because the simulation slows down when other threads own its objects. Not kept.
- Events stay the plain tuples that marshal returns, customers are written once per block, and the report gets shipped units from the stock balance and hours by bisection instead of loops over all movements: before 0.281, after 0.263. Kept.
- The parsers start before stock.csv is read, and the choice of a warehouse to wait in is a plain loop that rounds costs only for warehouses with the most units: before 0.263, after 0.255. Kept.
- Results in shared memory instead of through the pipes, to save copies: before 0.252, after 0.252. Not kept, as it needs more code.
- Times as floats instead of integers that need two digits inside Python, for which comparing, adding and sorting are slower: before 0.252, after 0.242. Kept.
- Shipments keep their duration, so the report doesn't have to look into each order: before 0.237, after 0.239 in an interleaved comparison, but the fastest run and the report alone (orders 7.7 -> 3.8 ms) got better. Kept.
- Distances are sent as packed bytes instead of 8 numbers per order: before 0.239, after 0.229. Kept.
