# Compress with Zstandard

`compression.zstd` came with Python 3.14. On log lines, zstd at its default level 3 was @@ratio: compress log lines, zstd level 3@@ faster than gzip at level 1, and decompressing was @@ratio: decompress log lines, zstd.decompress@@ faster. The result was smaller as well. Against gzip's default level 6 that depends on the data: the logs got smaller (15.0% against 15.7% of the size), Python source code larger (25.9% against 24.6%).

```python
from compression import zstd

data = zstd.compress(text.encode())  # level 3 by default
text = zstd.decompress(data).decode()

checked = {zstd.CompressionParameter.checksum_flag: 1}  # for files that you keep
with zstd.open("app.log.zst", "wt", encoding="utf-8", options=checked) as file:
    file.write(text)
```

**zstd stores no checksum unless you ask for one.** A damaged file then often decompresses into wrong data without an error. gzip always checks. The flag cost little: @@time: compress log lines, zstd level 3, checksum@@ instead of @@time: compress log lines, zstd level 3@@.

`tarfile`, `zipfile` and `shutil` read and write zstd as well: `tarfile.open("backup.tar.zst", "w:zst", options=checked)`. A zip file has checksums of its own.

For many small pieces, keep one `ZstdCompressor` and call `compressor.compress(piece, compressor.FLUSH_FRAME)`. If they are similar, [train a dictionary](../zstd-dictionaries/README.md) too.

## Use it when

- You control both ends: caches, logs, backups, messages between your own services.

## Don't use it when

- The other side only reads gzip. Many tools and older programs do. The package [isal](https://github.com/pycompression/python-isal) writes the same format: `igzip.compress(data, 1)` was @@ratio: compress log lines, isal level 1@@ faster than gzip at level 1. The result was nearly as small as from level 6 on the logs, and as from level 1 on source code.
- You think of level 19 for data that is read a few times. It was @@ratio: compress log lines, zstd level 19, slower@@ slower than gzip level 1. Try level 1 first, which beat level 3 on the logs.
- The Python build lacks `libzstd`. The module is optional, so `import compression.zstd` can fail on a custom build.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2026-12-30, full run, 50 ms timings.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| compress | `gzip level 1: 18.1% of the size` | 1.22 ms ±1%, baseline | 1.22 ms ±1%, baseline | 1.22 ms ±1%, baseline |
| compress | `gzip level 6: 15.7% of the size` | 3.09 ms ±2%, 2.53× slower | 3.05 ms ±1%, 2.51× slower | 3.06 ms ±1%, 2.51× slower |
| compress | `zstd level 1: 13.9% of the size` | 491 µs ±2%, 2.49× faster | 481 µs ±1%, 2.53× faster | 488 µs ±2%, 2.50× faster |
| compress | `zstd level 3: 15.0% of the size` | 572 µs ±2%, 2.14× faster | 560 µs ±1%, 2.17× faster | 574 µs ±2%, 2.12× faster |
| compress | `zstd level 19: 10.6% of the size` | 86.8 ms ±2%, 71.10× slower | 85.5 ms ±1%, 70.21× slower | 84.9 ms ±1%, 69.61× slower |
| decompress | `gzip.decompress` | 483 µs ±1%, baseline | 482 µs ±0%, baseline | 517 µs ±2%, baseline |
| decompress | `zstd.decompress` | 159 µs ±1%, 3.04× faster | 159 µs ±2%, 3.04× faster | 202 µs ±2%, 2.56× faster |

The size after each level is part of its name.

## Sources

- [`compression.zstd`](https://docs.python.org/3.15/library/compression.zstd.html)
- [PEP 784, Adding Zstandard to the standard library](https://peps.python.org/pep-0784/)
