Fri Jan  1 06:22:18 UTC 2027

Times are the median (and minimum) of several runs of the whole program on data/, including `uv run`.

- Original: 1540 ms (1534).
- New structure, written in one go: events as tuples with integer times; 4 processes parse the events, measure distances and send the result with marshal; warehouses are tried from the nearest on, and the search ends when no other can be cheaper; rounding only for nearly equal costs; waiting orders indexed by product; only light imports; no garbage collection; no cleanup at the end. 1540 -> 363 ms (343). Kept.
- PYTHON_JIT=1 and PYTHON_PYMALLOC_HUGEPAGES=1: 360 -> 357 and 351 ms, within the noise. Not kept.
- Simulate while parsing: 3 processes parse small parts in turn, the main process simulates what has arrived, and starts again if an event turns out to come too late. With marshal.load from the pipe: 363 -> 509 ms, as it reads in tiny pieces. Not kept.
- The same with the size before each message, marshal.loads and a 1 MB pipe buffer: 363 -> 266 ms (259). Kept.
- Ship with one loop over the lines instead of two; total of each hour with bisect, sum and map. Another process describes the warehouses after the simulation: 266 -> 280 ms, because both processes copy the memory pages they touch. Not kept.
- The same without the other process: 266 -> 253 ms (249). Kept.
- Parts of 80 kB, 150 kB or 600 kB instead of 300 kB: 256 -> 264, 263 and 261 ms; 4 parsers instead of 3: 295 ms, as the simulation then shares its CPU. Not kept.
- Python options -I -S or -S -E: 256 -> 253 ms. Kept for later, see below.
- Small parts first, then growing, for an early start: 256 -> 256 ms alone. Kept, because it helps with the next changes.
- Send equal customer names once: 256 -> 252 ms. Kept.
- Map the file into memory instead of reading and copying it before the parsers start; median of floats instead of big integers, which sort slower: 252 -> 242 ms (240). Kept.
- No json.loads for odd lines, because importing json is slow: 242 -> 242 ms (238). Kept.
- Flush the pipe after each part: 242 -> 241 ms (238). Kept, as the first parts arrive at once.
- Look up the rules of the service instead of repeating the numbers, as it's easier to maintain: simulation alone 117 -> 121 ms. Dividing the integer backlog by 60e6 was slower, too: not kept.
- Times as floats (exact here) instead of big integers: 245 -> 235 ms (231), simulation 110 ms. Kept.
- RUN.txt with PYTHON_JIT=1 and -S: 232 -> 226 ms (224), compared in turns. Kept. PYTHONMALLOC=mimalloc and PYTHON_PYMALLOC_HUGEPAGES=1 on top: 225 and 226 ms, no clear gain. Not kept.
- Distance formula written out in find_route: would save 7 of 110 ms in each parser, but the program would no longer use distance_km. Not kept.
- Each warehouse adds up its movements when they are booked, instead of a loop over all movements at the end; late orders with a comprehension: 229 -> 225 ms (220), in turns. Kept.
- Parsers send only the nearest 4 distances, the rest is measured when needed, to unpack less: 223 -> 259 ms (3: 272, 2: 297, 6: 251 ms), because busy warehouses make many orders look farther. Not kept.
- Parts of at most 200 kB or 800 kB instead of 400 kB: 224 -> 226 and 230 ms; first part of 30 kB instead of 60 kB: 224 ms. Not kept.
- Intern the product names, so that lookups find the same string object: 226 -> 222 ms (218), in turns. Kept.

Final: 1530 -> 222 ms (218) with the line in RUN.txt, 223 ms without it (original and final measured in turns).
Also compared with the original on 11 other inputs: other sizes, little stock, broken lines, CR LF, shuffled, reversed and empty events.
