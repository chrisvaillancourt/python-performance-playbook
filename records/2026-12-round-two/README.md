# Records of round two

What was produced on 30 December 2026 while the second round of notes was written, and didn't fit into a note. Nothing here is advice. Use it to check how a number came about, or to compare a new run with the old ones.

- `results/`: every table that `scripts/bench.py` printed for the notes of that round, in the order in which the runs finished. It includes the repeats, the runs on a noisy machine, and runs with benchmarks that were replaced after a review, so some tables differ from the published ones for a good reason. A heading says which table is in the note.
- `agents/`: the instructions, the logs and the final reports of the two agents in [the case study](../../case-studies/daily-report/README.md). Their programs are in [its folder](../../case-studies/daily-report/agents).
- `reviews/`: what the reviewers found, in three reports, and a check of claims about Cython, mypyc, Numba and cffi, which couldn't read their documentation that day. It was read on 1 January 2027, and the claims hold. Most findings led to a change. Some were wrong: for example, all four processes of `start-workers` did get a task.

`SCRATCH`, `PROGRAM` and `REPOSITORY` stand for folders on the machine of that day.

## What the reviews teach

The same kinds of mistakes came back in all three reviews:

| Mistake | Example | What it did |
|---|---|---|
| The best alternative was missing | base64 was compared only with an older Python | "The standard library caught up" was wrong: a package is 13 times faster |
| The data flattered one variant | Lookup strings were the same objects as the keys | The gain from tuple keys shrank from 6.5 to 4.8 times |
| | All search texts began with the same characters | One regular expression looked 8 times faster, and is slower than the plain loop for other texts |
| The variants did different work | zlib prepared its dictionary for every message, zstd once | zlib looked five times slower than it is |
| Only a part of the work was measured | Adding prices, without reading them | The advice on `Decimal` and integer cents turned around twice |
| The cause was a guess | "Because the JIT goes on compiling" | One of the slow programs had stopped compiling |
