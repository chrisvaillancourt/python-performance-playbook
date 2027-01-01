Fri Jan  1 06:22:30 UTC 2027

Times are for the whole program on data/, median of 15 runs unless noted.

| Change | Why | Before | After | Kept |
|---|---|---|---|---|
| Rewrite: 4 forked processes, each with a part of the bytes; postings for query terms only; term cache by token; top 5 without sorting everything; no re/json/dataclasses/pathlib/typing imports; `-I -S` | Nearly all time went into terms, scoring and excerpts, and all of it can be split | 1754 ms | 158 ms | yes |
| Excerpts: reuse the terms from indexing, count windows with two pointers, look only at the tokens that change; add scores of several terms with map and dict.update | describe_result took 31 of 180 ms in a worker, after that 9 | 158 (min 150) ms | 182 (min 148) ms, very noisy; 30 ms less under the profiler | yes |
| Map tokens to terms as soon as a document is parsed (no second split, token strings are freed at once), cache terms by lower-case word, sort only scores near the highest. From here on: first quartile of 25 runs, versions taking turns, because the machine is noisy | Parsing and terms were the largest phase | 153.9 ms | 143.6 ms | yes |
| MaxScore pruning: leave out documents that have only the weakest terms of a query | Only the best 5 are shown | 143.6 ms | 149.0 ms | no: it halved the candidates, but the bounds cost more |
| Compute the scores of all query terms in one pass, without postings before | Saves building a second set of dicts | 143.6 ms | 140.8 ms | yes |
| PYTHONMALLOC=mimalloc, PYTHONMALLOC=malloc, PYTHON_JIT=1, -O, PYTHON_PYMALLOC_HUGEPAGES=1 | Options of the interpreter | 138.4 ms | 137.7, 150.9, 138.5, 136.9 ms; huge pages 182 against 170 ms | no: within noise or slower |
| Split the text of an excerpt only up to the end of its window | The rest isn't shown | min 143.3 ms, CPU 481 ms | min 138.5 ms, CPU 468 ms (minimum, as the machine got noisier) | yes |
| MaxScore-free adding of scores in other orders (count all terms of documents with several at once) | Saves copies of dicts | 11 ms for all queries | 12 to 16 ms | no |
| Filter by author with sets of document numbers, and by both dates in one pass | Filters took as long as scoring | min 138.5 ms, CPU 468 ms | min 135.2 ms, CPU 455 ms | yes |
| Look up endings by their last letter | Saves tests in stem() | 132.9 ms | 134.9 ms | no: within noise |
| Send only the places of the chosen results back to the processes | Smaller message | 134.8 ms | 140.9 ms | no: within noise |
| Remove the type annotations | Compiling program.py takes about 7 ms at each start | 134.9 ms | 135.3 ms | no: within noise |

Final, with the machine quiet: original 1739.5 ms (minimum 1739.5), final version 132.9 ms (minimum 129.7).
Checked against the original on about 150 random folders with strange input (with one and with several processes) and on data of other seeds and sizes.
