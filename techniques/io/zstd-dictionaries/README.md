# Train a Zstandard dictionary for small, similar messages

Small messages hardly shrink by themselves: 2,000 JSON events of about 100 bytes kept 99% of their size with zstd. With a dictionary trained on earlier events they shrank to 42%.

How you use the dictionary decides about the speed. `zstd.compress(message, zstd_dict=dictionary)` prepares the dictionary again in every call, and was @@ratio: compress, zstd.compress(zstd_dict=d)@@ slower than compressing without one. One `ZstdCompressor` that is kept for all messages was @@ratio: compress, one ZstdCompressor(zstd_dict=d)@@ faster than `zstd.compress` without a dictionary: @@time for one message: one ZstdCompressor(zstd_dict=d)@@ for a message in place of @@time for one message: zstd.compress@@. Keeping the compressor pays off without a dictionary too, with @@ratio: compress, one ZstdCompressor@@.

```python
dictionary = zstd.train_dict(samples, 8192)  # once, from a few thousand real messages
Path("events.dict").write_bytes(dictionary.dict_content)

dictionary = zstd.ZstdDict(Path("events.dict").read_bytes())
compressor = zstd.ZstdCompressor(zstd_dict=dictionary.as_digested_dict)  # keep it
packed = compressor.compress(message, zstd.ZstdCompressor.FLUSH_FRAME)
message = zstd.decompress(packed, zstd_dict=dictionary)
```

**Reading** is slow with the standard library: `zstd.decompress` took @@time for one message: decompress, zstd.decompress(zstd_dict=d)@@ for each message, because it needs a new decompressor every time. The package [zstandard](https://pypi.org/project/zstandard/) reads the same data and keeps its decompressor, which was @@ratio: decompress, zstandard, one ZstdDecompressor(dict_data=d)@@ faster. Use it if you read many small messages. It differs in two points: data that was compressed as a stream needs `max_output_size=`, and of several frames in one `bytes` it returns only the first, without an error.

```python
same_dictionary = zstandard.ZstdCompressionDict(Path("events.dict").read_bytes())
decompressor = zstandard.ZstdDecompressor(dict_data=same_dictionary)  # keep one for each thread
message = decompressor.decompress(packed)
```

**Size and training.** Dictionaries of 1, 8 and 64 KiB worked equally well here, because the events are simple. Try a small one first. Training took @@time: train, from 1,000 messages@@ to @@time: train, from 5,000 messages@@, so it isn't worth saving on. 100 messages gave 52%, and 1,000 gave the full 42%.

**When the data changes**, a dictionary gets worse, and nothing breaks. After two new fields and new event names, the old dictionary still brought the messages to 68%, against 90% without one. A new dictionary reached 30%. For log lines, a completely different kind of data, the dictionary for JSON made the result slightly larger than none (126% against 118% of the original size). Watch the ratio in production, and train again when it rises. [sizes.py](sizes.py) prints these sizes.

Whoever reads the data needs exactly the same dictionary. Keep every version you have used, for as long as data exists that was written with it. `zstd.get_frame_info(packed).dictionary_id` tells which one a message needs.

**Personal data.** A dictionary consists of pieces of the samples, readable as they are. In a check with invented messages, a dictionary of 4 KiB contained 82 complete email addresses. Everyone who reads the messages needs the dictionary, so train it on messages without secrets, or on invented ones.

## Use it when

- You store or send many small messages, each by itself, that look alike: events, cache entries, rows of JSON.

## Don't use it when

- You can put many messages into one block. In one frame and without a dictionary, the same 2,000 messages shrank to 18%. That took @@time: compress, all in one frame@@ in place of @@time: compress, one ZstdCompressor(zstd_dict=d)@@ with a kept compressor.
- The messages are large. Then they contain repetition of their own. Compare both on your data. It isn't measured here.
- You can't make sure that both sides have the dictionary.

## Results

CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, Linux x86_64. 2027-01-01, full run, 50 ms timings, 10 processes. 10 of 13 timings vary by more than 10%.

| Case | Variant | default |
|---|---|---|
| compress | `zstd.compress: 99% of the size` | 44.2 ms ±11%, baseline |
| compress | `one ZstdCompressor: 99% of the size` | 6.05 ms ±14%, 7.31× faster |
| compress | `zstd.compress(zstd_dict=d): 42% of the size` | 75.1 ms ±14%, 1.70× slower |
| compress | `one ZstdCompressor(zstd_dict=d): 42% of the size` | 1.82 ms ±21%, 24.33× faster |
| compress | `zlib with zdict, copies of one compressor: 39% of the size` | 18.2 ms ±11%, 2.42× faster |
| compress | `all in one frame, no dictionary: 18% of the size` | 648 µs ±13%, 68.25× faster |
| decompress | `zstd.decompress(zstd_dict=d)` | 39.7 ms ±7%, baseline |
| decompress | `zstd.decompress, no dictionary` | 43 ms ±8%, within noise |
| decompress | `zlib with zdict` | 20.9 ms ±9%, 1.90× faster |
| decompress | `zstandard, one ZstdDecompressor(dict_data=d)` | 799 µs ±22%, 49.67× faster |
| decompress | `zstandard, one ZstdDecompressor, no dictionary` | 3.25 ms ±12%, 12.21× faster |
| train a dictionary of 8 KiB | `from 1,000 messages` | 14 ms ±14%, baseline |
| train a dictionary of 8 KiB | `from 5,000 messages` | 46.8 ms ±13%, 3.35× slower |

Each variant handles 2,000 messages. The dictionaries were trained on up to 5,000 earlier messages from the same generator. Real messages vary more, so expect a smaller saving than here. The share of the size after compression is part of each name.

zlib also takes a dictionary, any bytes that look like the data. It made the messages a little smaller, and with the standard library alone it was @@ratio: decompress, zlib with zdict@@ faster to read. For writing, prepare one `zlib.compressobj(zdict=...)` and call `.copy()` on it for each message. That took @@time for one message: compress, zlib with zdict@@.

## Sources

- [`compression.zstd`: dictionaries](https://docs.python.org/3.15/library/compression.zstd.html#zstandard-dictionaries)
- [zstandard](https://pypi.org/project/zstandard/), version 0.26.0. It has no wheel for the free-threaded build
- [`zlib.compressobj(zdict=)`](https://docs.python.org/3.15/library/zlib.html#zlib.compressobj)
- [A test](../../../tests/test_claims.py) for the readable addresses and for the id of the dictionary
