"""Write 2,000 records as JSON to an in-memory file, and encode one small record."""

import io
import json
from typing import Any

RECORDS: list[dict[str, Any]] = [
    {"id": i, "name": f"user{i}", "score": i * 0.37, "tags": ["a", "b"], "active": True}
    for i in range(2000)
]


def dump() -> str:
    file = io.StringIO()
    json.dump(RECORDS, file)
    return file.getvalue()


def dumps_and_write() -> str:
    file = io.StringIO()
    file.write(json.dumps(RECORDS))
    return file.getvalue()


def small_with_options() -> str:
    return "\n".join([json.dumps(record, separators=(",", ":")) for record in RECORDS])


def small_with_encoder() -> str:
    encode = json.JSONEncoder(separators=(",", ":")).encode
    return "\n".join([encode(record) for record in RECORDS])


CASES = {
    "one big document": {
        "json.dump(records, file)": dump,
        "file.write(json.dumps(records))": dumps_and_write,
    },
    "one line for each record": {
        "json.dumps(record, separators=...)": small_with_options,
        "one JSONEncoder(separators=...)": small_with_encoder,
    },
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for case, variants in CASES.items():
        for name, func in variants.items():
            runner.bench_func(f"{case}: {name}", func, metadata={"case": case, "variant": name})
