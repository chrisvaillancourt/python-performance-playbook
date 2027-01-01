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

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 4 of 45 timings vary by more than 10%.

| Case | Variant | default | default + JIT | free-threaded |
|---|---|---|---|---|
| compress log lines | `gzip level 1: 18.1% of the size` | 1.25 ms ±2%, baseline | 1.29 ms ±4%, baseline | 1.29 ms ±2%, baseline |
| compress log lines | `gzip level 6: 15.7% of the size` | 3.21 ms ±0%, 2.56× slower | 3.2 ms ±1%, 2.49× slower | 3.24 ms ±6%, 2.51× slower |
| compress log lines | `isal level 1, gzip format: 16.0% of the size` | 307 µs ±1%, 4.09× faster | 305 µs ±1%, 4.22× faster | 310 µs ±1%, 4.16× faster |
| compress log lines | `zstd level 1: 13.9% of the size` | 509 µs ±1%, 2.46× faster | 497 µs ±2%, 2.58× faster | 527 µs ±11%, 2.45× faster |
| compress log lines | `zstd level 3: 15.0% of the size` | 587 µs ±1%, 2.14× faster | 564 µs ±2%, 2.28× faster | 602 µs ±1%, 2.14× faster |
| compress log lines | `zstd level 3, checksum: 15.0% of the size` | 609 µs ±1%, 2.06× faster | 604 µs ±2%, 2.13× faster | 631 µs ±1%, 2.04× faster |
| compress log lines | `zstd level 19: 10.6% of the size` | 90.1 ms ±2%, 71.85× slower | 90.2 ms ±8%, 70.21× slower | 94.2 ms ±2%, 73.08× slower |
| compress source code | `gzip level 1: 30.4% of the size` | 2.49 ms ±6%, baseline | 2.41 ms ±2%, baseline | 2.46 ms ±1%, baseline |
| compress source code | `gzip level 6: 24.6% of the size` | 9.56 ms ±0%, 3.84× slower | 9.36 ms ±6%, 3.88× slower | 9.49 ms ±1%, 3.85× slower |
| compress source code | `isal level 1, gzip format: 29.6% of the size` | 655 µs ±1%, 3.80× faster | 650 µs ±2%, 3.71× faster | 650 µs ±2%, 3.79× faster |
| compress source code | `zstd level 3: 25.9% of the size` | 1.19 ms ±1%, 2.09× faster | 1.17 ms ±2%, 2.06× faster | 1.19 ms ±2%, 2.06× faster |
| decompress log lines | `gzip.decompress` | 509 µs ±0%, baseline | 506 µs ±3%, baseline | 530 µs ±2%, baseline |
| decompress log lines | `igzip.decompress` | 190 µs ±0%, 2.68× faster | 190 µs ±0%, 2.67× faster | 191 µs ±0%, 2.78× faster |
| decompress log lines | `zstd.decompress` | 168 µs ±1%, 3.03× faster | 170 µs ±11%, 2.97× faster | 202 µs ±3%, 2.63× faster |
| decompress log lines | `zstd.decompress, checksum` | 206 µs ±16%, 2.47× faster | 194 µs ±1%, 2.61× faster | 236 µs ±12%, 2.25× faster |

The size after each level is part of its name.

## Sources

- [`compression.zstd`](https://docs.python.org/3.15/library/compression.zstd.html)
- [PEP 784, Adding Zstandard to the standard library](https://peps.python.org/pep-0784/)
