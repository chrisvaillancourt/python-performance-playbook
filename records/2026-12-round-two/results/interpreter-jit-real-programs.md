# interpreter/jit-real-programs

## Finished 2026-12-30 06:27 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | default | default + JIT |
|---|---|---|
| `chess: count positions` | 7.78 ms ±21%, baseline | 7.42 ms ±2%, within noise |
| `docutils: page to HTML` | 6.97 ms ±28%, baseline | 6.35 ms ±8%, within noise |
| `html5lib: parse a page` | 2.64 ms ±6%, baseline | 2.69 ms ±3%, within noise |
| `lark: parse JSON` | 2.22 ms ±1%, baseline | 2.02 ms ±1%, 1.10× faster |
| `markdown-it-py: render` | 1.08 ms ±4%, baseline | 1.32 ms ±3%, 1.22× slower |
| `networkx: centrality` | 3.5 ms ±2%, baseline | 4.26 ms ±1%, 1.22× slower |
| `pyaes: encrypt 1 KiB` | 1.01 ms ±1%, baseline | 939 µs ±1%, 1.07× faster |
| `pycparser: parse C` | 2.69 ms ±3%, baseline | 3.58 ms ±14%, 1.33× slower |
| `pygments: highlight` | 4.05 ms ±2%, baseline | 3.91 ms ±2%, within noise |
| `segno: make a QR code` | 1.73 ms ±1%, baseline | 1.35 ms ±1%, 1.28× faster |
| `simpy: simulate a queue` | 2.54 ms ±3%, baseline | 2.4 ms ±3%, within noise |
| `sqlglot: translate SQL` | 1.93 ms ±5%, baseline | 2.37 ms ±1%, 1.23× slower |
| `sympy: expand and factor` | 13 ms ±2%, baseline | 15.1 ms ±2%, 1.16× slower |
| `tinycss2: parse CSS` | 2.43 ms ±3%, baseline | 2.08 ms ±3%, 1.17× faster |

## Finished 2026-12-30 07:04 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Variant | default | default + JIT |
|---|---|---|
| `chess: count positions` | 6.81 ms ±1%, baseline | 7.5 ms ±1%, 1.10× slower |
| `docutils: page to HTML` | 5.77 ms ±9%, baseline | 6.42 ms ±8%, within noise |
| `html5lib: parse a page` | 2.71 ms ±6%, baseline | 2.82 ms ±9%, within noise |
| `lark: parse JSON` | 2.19 ms ±1%, baseline | 2.07 ms ±11%, within noise |
| `markdown-it-py: a varied page` | 1.05 ms ±0%, baseline | 1.33 ms ±4%, 1.26× slower |
| `markdown-it-py: only paragraphs` | 2.68 ms ±5%, baseline | 2.17 ms ±4%, 1.24× faster |
| `networkx: centrality` | 3.53 ms ±2%, baseline | 4.66 ms ±23%, 1.32× slower |
| `pyaes: encrypt 1 KiB` | 1 ms ±0%, baseline | 948 µs ±3%, 1.06× faster |
| `pycparser: parse C` | 2.76 ms ±4%, baseline | 3.38 ms ±9%, 1.22× slower |
| `pygments: highlight` | 4.03 ms ±1%, baseline | 3.9 ms ±1%, 1.03× faster |
| `segno: make a QR code` | 1.73 ms ±0%, baseline | 1.36 ms ±1%, 1.27× faster |
| `simpy: simulate a queue` | 2.55 ms ±3%, baseline | 2.44 ms ±4%, within noise |
| `sqlglot: translate SQL` | 2 ms ±10%, baseline | 2.37 ms ±1%, 1.18× slower |
| `sympy: expand and factor` | 13.1 ms ±2%, baseline | 15 ms ±1%, 1.15× slower |
| `tinycss2: parse CSS` | 2.43 ms ±3%, baseline | 2.12 ms ±4%, 1.15× faster |
