# io/zstd-dictionaries

## Finished 2026-12-30 08:44 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| compress | `no dictionary: 99% of the size` | 31.3 ms ±8%, baseline |
| compress | `one ZstdCompressor, no dictionary: 99% of the size` | 5.86 ms ±9%, 5.35× faster |
| compress | `zstd_dict=d, 8 KiB: 39% of the size` | 62.5 ms ±13%, 1.99× slower |
| compress | `zstd_dict=d.as_digested_dict, 8 KiB: 39% of the size` | 28.9 ms ±11%, within noise |
| compress | `one ZstdCompressor, 1 KiB: 38% of the size` | 1.58 ms ±24%, 19.78× faster |
| compress | `one ZstdCompressor, 8 KiB: 39% of the size` | 1.45 ms ±13%, 21.55× faster |
| compress | `one ZstdCompressor, 64 KiB: 39% of the size` | 1.54 ms ±22%, 20.37× faster |
| compress | `zlib with zdict, 32 KiB: 33% of the size` | 80.5 ms ±4%, 2.57× slower |
| compress | `all in one frame, no dictionary: 17% of the size` | 455 µs ±7%, 68.94× faster |
| decompress | `no dictionary` | 32.9 ms ±6%, baseline |
| decompress | `zstd_dict=d, 8 KiB` | 30.4 ms ±2%, within noise |
| decompress | `zstd_dict=d, 64 KiB` | 30.4 ms ±2%, within noise |
| decompress | `zlib with zdict, 32 KiB` | 19.1 ms ±0%, 1.72× faster |
| messages with new fields | `no dictionary: 90% of the size` | 30.9 ms ±1%, baseline |
| messages with new fields | `the old dictionary, 8 KiB: 65% of the size` | 1.98 ms ±12%, 15.61× faster |
| messages with new fields | `a new dictionary, 8 KiB: 27% of the size` | 1.31 ms ±2%, 23.66× faster |
| dictionary from fewer samples | `8 KiB from 5,000 messages: 39% of the size` | 1.32 ms ±2%, baseline |
| dictionary from fewer samples | `8 KiB from 1,000 messages: 39% of the size` | 1.43 ms ±20%, within noise |
| dictionary from fewer samples | `8 KiB from 100 messages: 46% of the size` | 1.43 ms ±8%, within noise |
| log lines | `no dictionary: 118% of the size` | 26.3 ms ±11%, baseline |
| log lines | `the dictionary for JSON, 8 KiB: 126% of the size` | 1.32 ms ±15%, 20.02× faster |
| train a dictionary | `8 KiB from 1,000 messages` | 12.3 ms ±13%, baseline |
| train a dictionary | `8 KiB from 5,000 messages` | 46.5 ms ±9%, 3.78× slower |
| train a dictionary | `64 KiB from 5,000 messages` | 54.9 ms ±19%, 4.47× slower |

## Finished 2026-12-30 09:46 UTC

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| compress | `no dictionary: 99% of the size` | 32.3 ms ±11%, baseline |
| compress | `one ZstdCompressor, no dictionary: 99% of the size` | 6.48 ms ±15%, 4.98× faster |
| compress | `zstd_dict=d, 8 KiB: 42% of the size` | 64.1 ms ±12%, 1.99× slower |
| compress | `zstd_dict=d.as_digested_dict, 8 KiB: 42% of the size` | 27 ms ±3%, 1.20× faster |
| compress | `one ZstdCompressor, 1 KiB: 42% of the size` | 1.41 ms ±3%, 22.94× faster |
| compress | `one ZstdCompressor, 8 KiB: 42% of the size` | 1.65 ms ±20%, 19.61× faster |
| compress | `one ZstdCompressor, 64 KiB: 43% of the size` | 1.65 ms ±22%, 19.56× faster |
| compress | `zlib with zdict, 32 KiB: 39% of the size` | 81.6 ms ±6%, 2.53× slower |
| compress | `all in one frame, no dictionary: 18% of the size` | 486 µs ±5%, 66.51× faster |
| decompress | `no dictionary` | 32.7 ms ±5%, baseline |
| decompress | `zstd_dict=d, 8 KiB` | 31.7 ms ±5%, within noise |
| decompress | `zstd_dict=d, 64 KiB` | 32.5 ms ±9%, within noise |
| decompress | `zlib with zdict, 32 KiB` | 19.3 ms ±2%, 1.69× faster |
| messages with new fields | `no dictionary: 90% of the size` | 33.1 ms ±10%, baseline |
| messages with new fields | `the old dictionary, 8 KiB: 68% of the size` | 2.28 ms ±22%, 14.49× faster |
| messages with new fields | `a new dictionary, 8 KiB: 30% of the size` | 1.51 ms ±13%, 21.97× faster |
| dictionary from fewer samples | `8 KiB from 5,000 messages: 42% of the size` | 1.58 ms ±18%, baseline |
| dictionary from fewer samples | `8 KiB from 1,000 messages: 42% of the size` | 1.65 ms ±27%, within noise |
| dictionary from fewer samples | `8 KiB from 100 messages: 52% of the size` | 1.84 ms ±21%, within noise |
| log lines | `no dictionary: 118% of the size` | 27.5 ms ±16%, baseline |
| log lines | `the dictionary for JSON, 8 KiB: 126% of the size` | 1.35 ms ±15%, 20.33× faster |
| train a dictionary | `8 KiB from 1,000 messages` | 12.8 ms ±15%, baseline |
| train a dictionary | `8 KiB from 5,000 messages` | 48.4 ms ±7%, 3.79× slower |
| train a dictionary | `64 KiB from 5,000 messages` | 66.7 ms ±24%, 5.23× slower |

## Finished 2026-12-30 11:52 UTC. This is the table in the note

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default |
|---|---|---|
| compress | `no dictionary: 99% of the size` | 31.9 ms ±7%, baseline |
| compress | `one ZstdCompressor, no dictionary: 99% of the size` | 6.86 ms ±18%, 4.65× faster |
| compress | `zstd_dict=d, 8 KiB: 42% of the size` | 58.3 ms ±1%, 1.83× slower |
| compress | `zstd_dict=d.as_digested_dict, 8 KiB: 42% of the size` | 29.3 ms ±12%, within noise |
| compress | `one ZstdCompressor, 1 KiB: 42% of the size` | 1.41 ms ±2%, 22.59× faster |
| compress | `one ZstdCompressor, 8 KiB: 42% of the size` | 1.58 ms ±20%, 20.22× faster |
| compress | `one ZstdCompressor, 64 KiB: 43% of the size` | 1.65 ms ±14%, 19.34× faster |
| compress | `zlib with zdict, 32 KiB: 39% of the size` | 87.7 ms ±12%, 2.75× slower |
| compress | `zlib with zdict, copies of one compressor: 39% of the size` | 17.3 ms ±13%, 1.85× faster |
| compress | `all in one frame, no dictionary: 18% of the size` | 501 µs ±15%, 63.67× faster |
| decompress | `no dictionary` | 32.7 ms ±3%, baseline |
| decompress | `zstd_dict=d, 8 KiB` | 30.8 ms ±3%, within noise |
| decompress | `zstd_dict=d, 64 KiB` | 31.9 ms ±8%, within noise |
| decompress | `zlib with zdict, 32 KiB` | 19.2 ms ±1%, 1.70× faster |
| messages with new fields | `no dictionary: 90% of the size` | 31.1 ms ±2%, baseline |
| messages with new fields | `the old dictionary, 8 KiB: 68% of the size` | 2.09 ms ±3%, 14.90× faster |
| messages with new fields | `a new dictionary, 8 KiB: 30% of the size` | 1.55 ms ±22%, 20.06× faster |
| dictionary from fewer samples | `8 KiB from 5,000 messages: 42% of the size` | 1.49 ms ±8%, baseline |
| dictionary from fewer samples | `8 KiB from 1,000 messages: 42% of the size` | 1.45 ms ±6%, within noise |
| dictionary from fewer samples | `8 KiB from 100 messages: 52% of the size` | 1.79 ms ±24%, within noise |
| log lines | `no dictionary: 118% of the size` | 25.3 ms ±3%, baseline |
| log lines | `the dictionary for JSON, 8 KiB: 126% of the size` | 1.26 ms ±2%, 20.05× faster |
| train a dictionary | `8 KiB from 1,000 messages` | 12 ms ±4%, baseline |
| train a dictionary | `8 KiB from 5,000 messages` | 47.4 ms ±5%, 3.96× slower |
| train a dictionary | `64 KiB from 5,000 messages` | 53.1 ms ±5%, 4.44× slower |
