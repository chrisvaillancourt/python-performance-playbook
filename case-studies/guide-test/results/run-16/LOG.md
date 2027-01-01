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
- Inlined ranking and a round() made of float additions, as a first try: before 0.231, after 0.235; the simulation alone also slower. Not kept in that form (see the next line).
- Product names are interned in the parsers and the stock, so lookups find identical keys: before 0.223, after 0.220. Kept.
- Every warehouse has an entry for each product, so one lookup in a try block replaces two; the ranking is inlined with try, too: before 0.234, after 0.223. Kept.
- round() by float additions, tried again: before 0.220, after 0.218. Kept.
- Movements of an order appended by a comprehension (simulation alone 128 -> 135 ms), 100 or 400 kB blocks (0.231 -> 0.235), four parsers (0.231 -> 0.285). Not kept.
- One buffer for all results instead of a new one each time: before 0.2187, after 0.2185. Kept, as it also saves memory.
- Events are held back for 20 instead of 30 minutes, so less is sorted again: before 0.2185, after 0.2164. Kept.
- The median sorts only the values near it: before 0.2164, after 0.2151. Kept.
- The end of the events to handle is found by bisection, and the next expiration is kept as a number: before 0.2134, after 0.2122. Kept.
- A bound append method for movements in Simulation.ship: before 0.2122, after 0.2161. Not kept.
- Small first blocks so that the simulation begins sooner: before 0.2120, after 0.2130. Not kept.
- Parsers take the next free block instead of every third one, as one slow parser made the main process wait: before 0.2130, after 0.2125, and steadier while the machine is disturbed. Kept.
- Small savings in parse_order and distance_km: before 0.2125, after 0.2129. Not kept.
- The main process parses two blocks itself before the first result arrives: before 0.2118, after 0.2100 (four blocks: 0.2216). Kept.
- PYTHON_JIT=1 again, now that the loops are different: before 0.2085, after 0.2058 (`-I` and `-OO` made no clear difference). Kept, in RUN.txt.
