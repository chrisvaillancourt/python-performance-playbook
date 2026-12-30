# Train a Zstandard dictionary for small, similar messages

Small messages hardly shrink by themselves: 2,000 JSON events of about 100 bytes kept 99% of their size with zstd. With a dictionary trained on earlier events they shrank to 42%.

How you use the dictionary decides about the speed. `zstd.compress(message, zstd_dict=dictionary)` prepares the dictionary again in every call, and was 1.99× slower than compressing without one. One `ZstdCompressor` that is kept for all messages was 19.61× faster than `zstd.compress` without a dictionary: 0.8 µs for a message in place of 16 µs. Keeping the compressor pays off without a dictionary too, with 4.98×.

```python
dictionary = zstd.train_dict(samples, 8192)  # once, from a few thousand real messages
Path("events.dict").write_bytes(dictionary.dict_content)

dictionary = zstd.ZstdDict(Path("events.dict").read_bytes())
compressor = zstd.ZstdCompressor(zstd_dict=dictionary.as_digested_dict)  # keep it
packed = compressor.compress(message, zstd.ZstdCompressor.FLUSH_FRAME)
message = zstd.decompress(packed, zstd_dict=dictionary)
```

**Reading** took about 16 µs for each message, with or without a dictionary. `zstd.decompress` needs a new decompressor for every message, because a decompressor handles only one.

**Size and training.** Dictionaries of 1, 8 and 64 KiB worked equally well here, because the events are simple. Try a small one first. Training took 13 to 67 ms, so it isn't worth saving on. The number of samples matters more than the size: 100 messages gave 52%, and 1,000 gave the full 42%.

**When the data changes**, a dictionary gets worse, and nothing breaks. After two new fields and new event names, the old dictionary still brought the messages to 68%, against 90% without one. A new dictionary reached 30%. For log lines, a completely different kind of data, the dictionary for JSON made the result slightly larger than none (126% against 118% of the original size). Watch the ratio in production, and train again when it rises.

Whoever reads the data needs exactly the same dictionary. Keep every version you have used, for as long as data exists that was written with it. `zstd.get_frame_info(packed).dictionary_id` tells which one a message needs.

**Personal data.** A dictionary consists of pieces of the samples, readable as they are. In a check with invented messages, a dictionary of 4 KiB contained 82 complete email addresses. Everyone who reads the messages needs the dictionary, so train it on messages without secrets, or on invented ones.

## Use it when

- You store or send many small messages, each by itself, that look alike: events, cache entries, rows of JSON.

## Don't use it when

- You can put many messages into one block. In one frame and without a dictionary, the same 2,000 messages shrank to 18%. That took 0.5 ms in place of 1.7 ms with a kept compressor.
- The messages are large. Then they contain repetition of their own. Compare both on your data. It isn't measured here.
- You can't make sure that both sides have the dictionary.

## Results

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

Each variant handles 2,000 messages. The dictionaries were trained on up to 5,000 earlier messages from the same generator. Real messages vary more, so expect a smaller saving than here. The share of the size after compression is part of each name.

zlib also takes a dictionary, any bytes that look like the data. It made the messages a little smaller (39%) and was faster to read, but took 41 µs for each message to compress.

## Sources

- [`compression.zstd`: dictionaries](https://docs.python.org/3.15/library/compression.zstd.html#zstandard-dictionaries)
- [`zlib.compressobj(zdict=)`](https://docs.python.org/3.15/library/zlib.html#zlib.compressobj)
- [A test](../../../tests/test_claims.py) for the readable addresses and for the id of the dictionary
