# io/search-large-file

## Finished 2026-12-30 11:02 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 299 ms ±3%, baseline |
| one line, near the end | `path.read_bytes().find` | 159 ms ±8%, 1.88× faster |
| one line, near the end | `mmap.find` | 121 ms ±8%, 2.48× faster |
| one line, near the end | `read 1 MiB at a time, find` | 121 ms ±4%, 2.47× faster |
| one line, near the end | `grep -m 1 -F` | 81.9 ms ±2%, 3.65× faster |
| ten lines, spread over the file | `for line in file` | 3.5 s ±19%, baseline |
| ten lines, spread over the file | `path.read_bytes().find` | 747 ms ±9%, 4.68× faster |
| ten lines, spread over the file | `mmap.find` | 651 ms ±6%, 5.37× faster |
| one line, near the end, not in the cache | `for line in file` | 359 ms ±17%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 183 ms ±8%, 1.96× faster |
| one line, near the end, not in the cache | `mmap.find` | 122 ms ±2%, 2.94× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 127 ms ±7%, 2.82× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 126 ms ±5%, 2.84× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten lines, spread over the file | `for line in file` | 131 KiB |
| ten lines, spread over the file | `path.read_bytes().find` | 174 MiB |
| ten lines, spread over the file | `mmap.find` | 131 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |

## Finished 2026-12-30 11:55 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 298 ms ±6%, baseline |
| one line, near the end | `path.read_bytes().find` | 177 ms ±7%, 1.69× faster |
| one line, near the end | `mmap.find` | 122 ms ±3%, 2.44× faster |
| one line, near the end | `read 1 MiB at a time, find` | 119 ms ±1%, 2.50× faster |
| one line, near the end | `grep -m 1 -F` | 81 ms ±1%, 3.68× faster |
| ten lines, spread over the file | `for line in file` | 1.37 s ±4%, baseline |
| ten lines, spread over the file | `for line in file, one pattern for all` | 360 ms ±5%, 3.81× faster |
| ten lines, spread over the file | `path.read_bytes().find` | 647 ms ±14%, 2.12× faster |
| ten lines, spread over the file | `mmap.find` | 614 ms ±16%, 2.23× faster |
| one line, near the end, not in the cache | `for line in file` | 356 ms ±16%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 175 ms ±6%, 2.03× faster |
| one line, near the end, not in the cache | `mmap.find` | 127 ms ±5%, 2.81× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 124 ms ±3%, 2.86× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 129 ms ±2%, 2.76× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten lines, spread over the file | `for line in file` | 131 KiB |
| ten lines, spread over the file | `for line in file, one pattern for all` | 132 KiB |
| ten lines, spread over the file | `path.read_bytes().find` | 174 MiB |
| ten lines, spread over the file | `mmap.find` | 131 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |

## Finished 2026-12-30 12:41 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 301 ms ±4%, baseline |
| one line, near the end | `path.read_bytes().find` | 166 ms ±5%, 1.82× faster |
| one line, near the end | `mmap.find` | 114 ms ±6%, 2.64× faster |
| one line, near the end | `read 1 MiB at a time, find` | 119 ms ±4%, 2.54× faster |
| one line, near the end | `grep -m 1 -F` | 81.2 ms ±3%, 3.70× faster |
| ten lines, spread over the file | `for line in file` | 1.48 s ±9%, baseline |
| ten lines, spread over the file | `for line in file, one pattern for all` | 407 ms ±12%, 3.65× faster |
| ten lines, spread over the file | `path.read_bytes().find` | 632 ms ±9%, 2.35× faster |
| ten lines, spread over the file | `mmap.find` | 622 ms ±16%, 2.38× faster |
| ten lines, spread over the file | `mmap, one pattern for all` | 189 ms ±9%, 7.84× faster |
| one line, near the end, not in the cache | `for line in file` | 373 ms ±19%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 192 ms ±8%, 1.94× faster |
| one line, near the end, not in the cache | `mmap.find` | 123 ms ±6%, 3.04× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 132 ms ±8%, 2.83× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 129 ms ±4%, 2.88× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten lines, spread over the file | `for line in file` | 131 KiB |
| ten lines, spread over the file | `for line in file, one pattern for all` | 132 KiB |
| ten lines, spread over the file | `path.read_bytes().find` | 174 MiB |
| ten lines, spread over the file | `mmap.find` | 131 KiB |
| ten lines, spread over the file | `mmap, one pattern for all` | 133 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |

## Finished 2026-12-30 12:43 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, rough (`--fast`).

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 303 ms ±4%, baseline |
| one line, near the end | `path.read_bytes().find` | 159 ms ±4%, 1.90× faster |
| one line, near the end | `mmap.find` | 125 ms ±8%, 2.42× faster |
| one line, near the end | `read 1 MiB at a time, find` | 125 ms ±7%, 2.42× faster |
| one line, near the end | `grep -m 1 -F` | 81.1 ms ±1%, 3.73× faster |
| ten lines, spread over the file | `for line in file` | 1.48 s ±3%, baseline |
| ten lines, spread over the file | `for line in file, one pattern for all` | 377 ms ±6%, 3.91× faster |
| ten lines, spread over the file | `path.read_bytes().find` | 675 ms ±4%, 2.19× faster |
| ten lines, spread over the file | `mmap.find` | 651 ms ±11%, 2.27× faster |
| ten lines, spread over the file | `mmap, one pattern for all` | 182 ms ±2%, 8.13× faster |
| one line, near the end, not in the cache | `for line in file` | 384 ms ±18%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 171 ms ±8%, 2.25× faster |
| one line, near the end, not in the cache | `mmap.find` | 118 ms ±2%, 3.26× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 121 ms ±1%, 3.18× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 123 ms ±1%, 3.12× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten lines, spread over the file | `for line in file` | 131 KiB |
| ten lines, spread over the file | `for line in file, one pattern for all` | 132 KiB |
| ten lines, spread over the file | `path.read_bytes().find` | 174 MiB |
| ten lines, spread over the file | `mmap.find` | 131 KiB |
| ten lines, spread over the file | `mmap, one pattern for all` | 133 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |

## Finished 2026-12-30 12:51 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 417 ms ±20%, baseline |
| one line, near the end | `path.read_bytes().find` | 165 ms ±6%, 2.53× faster |
| one line, near the end | `mmap.find` | 120 ms ±12%, 3.49× faster |
| one line, near the end | `read 1 MiB at a time, find` | 122 ms ±5%, 3.42× faster |
| one line, near the end | `grep -m 1 -F` | 79.5 ms ±1%, 5.25× faster |
| ten texts that start the same | `for line in file` | 1.9 s ±20%, baseline |
| ten texts that start the same | `for line in file, one pattern for all` | 368 ms ±3%, 5.17× faster |
| ten texts that start the same | `path.read_bytes().find` | 668 ms ±11%, 2.84× faster |
| ten texts that start the same | `mmap.find` | 610 ms ±11%, 3.11× faster |
| ten texts that start the same | `mmap, one pattern for all` | 176 ms ±1%, 10.78× faster |
| ten texts that start differently | `for line in file` | 1.34 s ±1%, baseline |
| ten texts that start differently | `for line in file, one pattern for all` | 2.18 s ±10%, 1.63× slower |
| ten texts that start differently | `path.read_bytes().find` | 651 ms ±8%, 2.05× faster |
| ten texts that start differently | `mmap.find` | 647 ms ±7%, 2.07× faster |
| ten texts that start differently | `mmap, one pattern for all` | 1.91 s ±1%, 1.43× slower |
| one line, near the end, not in the cache | `for line in file` | 333 ms ±2%, baseline |
| one line, near the end, not in the cache | `path.read_bytes().find` | 179 ms ±7%, 1.86× faster |
| one line, near the end, not in the cache | `mmap.find` | 128 ms ±5%, 2.60× faster |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 124 ms ±3%, 2.68× faster |
| one line, near the end, not in the cache | `grep -m 1 -F` | 126 ms ±3%, 2.65× faster |

Peak memory allocated by one call, from `tracemalloc`:

| Case | Variant | default |
|---|---|---|
| one line, near the end | `for line in file` | 130 KiB |
| one line, near the end | `path.read_bytes().find` | 174 MiB |
| one line, near the end | `mmap.find` | 130 KiB |
| one line, near the end | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end | `grep -m 1 -F` | 366 KiB |
| ten texts that start the same | `for line in file` | 131 KiB |
| ten texts that start the same | `for line in file, one pattern for all` | 133 KiB |
| ten texts that start the same | `path.read_bytes().find` | 174 MiB |
| ten texts that start the same | `mmap.find` | 131 KiB |
| ten texts that start the same | `mmap, one pattern for all` | 134 KiB |
| ten texts that start differently | `for line in file` | 131 KiB |
| ten texts that start differently | `for line in file, one pattern for all` | 133 KiB |
| ten texts that start differently | `path.read_bytes().find` | 174 MiB |
| ten texts that start differently | `mmap.find` | 131 KiB |
| ten texts that start differently | `mmap, one pattern for all` | 134 KiB |
| one line, near the end, not in the cache | `for line in file` | 130 KiB |
| one line, near the end, not in the cache | `path.read_bytes().find` | 174 MiB |
| one line, near the end, not in the cache | `mmap.find` | 130 KiB |
| one line, near the end, not in the cache | `read 1 MiB at a time, find` | 3 MiB |
| one line, near the end, not in the cache | `grep -m 1 -F` | 366 KiB |
