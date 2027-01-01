# Two reviews of all notes

On 1 January 2027, five reviewers went through the 65 notes of the first round, and a sixth through the final state of the second round. A seventh [tested the new scripts and rules](tools.md). The six who read notes had the same [brief](brief.md), tried to disprove a finding before writing it down, and could run short scripts. The reports are here as they were written, before anything was corrected. The line numbers refer to the state of that day. `SCRATCH` and `REPOSITORY` stand for folders on the machine.

Their timings are rough, because they shared one machine. The numbers in the notes come from separate runs of the benchmarks afterwards, so some differ, and a few findings turned out smaller than reported.

After the corrections and the new measurements, three other reviewers went through everything once more:

- [the guide](cross-check-guide.md)
- [functions, objects, interpreter, profiling and startup](cross-check-functions-interpreter-guide.md)
- [collections, strings, bytes and old advice](cross-check-collections-strings-bytes.md)
- [concurrency, files, numbers and the case study](cross-check-concurrency-io-numbers.md)

They found about 45 more mistakes. The most important one was in the method: some benchmarks timed the same small input again and again, which the processor learns. With different inputs, `markupsafe` was no longer faster than `html.escape`, `heapq.nlargest` paid off for a few hundred items already, and a dict of six functions was no longer slower than `if`/`elif`. One reviewer also saw Numba fall behind for text, but that didn't repeat on the machine that measured the notes.

[repeats.md](repeats.md) is no report. It was made after the corrections, and lists the ratios that moved between two runs of the corrected benchmarks.
