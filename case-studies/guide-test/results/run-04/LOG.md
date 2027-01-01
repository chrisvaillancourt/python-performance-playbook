Fri Jan  1 06:22:23 UTC 2027

Times are medians of the whole program in ms, with `uv run` (about 20 of them), on data/.

| Change and reason | Before | After | Kept |
|---|---|---|---|
| Rewrite: 4 processes parse with the C scanner of `json` and rank the nearest warehouses; integer times, tuples as events, nearest warehouse first, queues of waiting orders by product, no slow imports, no garbage collection, `os._exit` | 1565 | 487 | yes |
| Python options `-I -S` (RUN.txt), which skip `site` | 487 | 431 | yes |
| `PYTHON_JIT=1`; huge pages; `PYTHONMALLOC=mimalloc`; free-threaded 3.15t, to compare | 431 | 425; 429; 447; 495 | no |
| Simulate while 3 processes still parse parts of the file; replay everything if a line came too late. Units moved are summed up during the simulation | 431 | 411 | yes |
| `NEAREST` 4, 5, 8; 4 workers; parts of 300 and 1200 KB | 411 | 397, 406, 407; 409; 407, 407 | no, noise |
| Workers send complete rankings (distances, shared positions) and keep the known customers; parts of 300 KB; durations collected while shipping instead of in the report; no `contextlib` | 386 | 336 | yes |
| Index instead of `zip` over the ranking; `ship` takes the units from the stock itself, which saves a loop | 282 | 270 | yes |
| One long function for choosing and shipping | 283 | no faster in the simulation alone | no |
| 2 workers; huge pages; mimalloc (again) | 270 | 275; 273; 270 | no |
| Workers start before the stock is read; durations as floats, which sort faster than big integers (the machine was noisy; compared in turns) | 343 | 329 | yes |
| Distances sent as packed `bytes` instead of tuples of numbers, to make `marshal.loads` faster | 323 | 323 | no, more code for nothing |
| `PYTHON_JIT=1` with `-S -P` (again, 30 runs in turns) | 323 | 332 | no |

The machine became slower during the session, so only the times within one row can be compared.
At the end, original and final program in turns, 9 runs each: median 1618 and 347 ms, minimum 1587 and 296 ms.
In a quieter phase the final structure took about 270 ms, and the original 1565 ms.
