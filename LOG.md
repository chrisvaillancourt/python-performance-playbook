Fri Jan  1 06:22:30 UTC 2027

Times are for the whole program on data/, median of 15 runs unless noted.

| Change | Why | Before | After | Kept |
|---|---|---|---|---|
| Rewrite: 4 forked processes, each with a part of the bytes; postings for query terms only; term cache by token; top 5 without sorting everything; no re/json/dataclasses/pathlib/typing imports; `-I -S` | Nearly all time went into terms, scoring and excerpts, and all of it can be split | 1754 ms | 158 ms | yes |
| Excerpts: reuse the terms from indexing, count windows with two pointers, look only at the tokens that change; add scores of several terms with map and dict.update | describe_result took 31 of 180 ms in a worker, after that 9 | 158 (min 150) ms | 182 (min 148) ms, very noisy; 30 ms less under the profiler | yes |
| Map tokens to terms as soon as a document is parsed (no second split, token strings are freed at once), cache terms by lower-case word, sort only scores near the highest. From here on: first quartile of 25 runs, versions taking turns, because the machine is noisy | Parsing and terms were the largest phase | 153.9 ms | 143.6 ms | yes |
| MaxScore pruning: leave out documents that have only the weakest terms of a query | Only the best 5 are shown | 143.6 ms | 149.0 ms | no: it halved the candidates, but the bounds cost more |
| Compute the scores of all query terms in one pass, without postings before | Saves building a second set of dicts | 143.6 ms | 140.8 ms | yes |
