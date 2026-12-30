"""Check statements in the notes that are about behavior, not speed."""

import datetime
import decimal
import json
import math
import mmap
import os
import signal
import subprocess
import sys
import uuid
from pathlib import Path

import pytest


def test_orjson_rounds_large_integers_without_an_error() -> None:
    orjson = pytest.importorskip("orjson")
    text = str(2**70 + 1)
    assert json.loads(text) == 2**70 + 1
    assert isinstance(orjson.loads(text), float)
    with pytest.raises(TypeError):
        orjson.dumps(2**64)


def test_json_encoders_treat_unusual_values_differently() -> None:
    orjson, msgspec = pytest.importorskip("orjson"), pytest.importorskip("msgspec")
    assert json.dumps(math.nan) == "NaN"
    assert orjson.dumps(math.nan) == msgspec.json.encode(math.nan) == b"null"
    with pytest.raises(orjson.JSONDecodeError):
        orjson.loads("NaN")
    with pytest.raises(msgspec.DecodeError):
        msgspec.json.decode("NaN")
    assert json.dumps({1: 2}) == '{"1": 2}'
    assert msgspec.json.encode({1: 2}) == b'{"1":2}'
    with pytest.raises(TypeError):
        orjson.dumps({1: 2})
    assert orjson.dumps({1: 2}, option=orjson.OPT_NON_STR_KEYS) == b'{"1":2}'
    for value in (uuid.UUID(int=1), datetime.datetime(2026, 12, 30, tzinfo=datetime.UTC)):
        assert json.loads(orjson.dumps(value)) and json.loads(msgspec.json.encode(value))
    assert msgspec.json.encode(decimal.Decimal("1.10")) == b'"1.10"'
    with pytest.raises(TypeError):
        orjson.dumps(decimal.Decimal("1.10"))


def test_json_errors_have_different_types() -> None:
    orjson, msgspec = pytest.importorskip("orjson"), pytest.importorskip("msgspec")
    assert issubclass(orjson.JSONDecodeError, json.JSONDecodeError)
    assert not issubclass(msgspec.DecodeError, json.JSONDecodeError)
    assert issubclass(msgspec.DecodeError, ValueError)


def test_a_struct_checks_types_and_ignores_unknown_fields() -> None:
    msgspec = pytest.importorskip("msgspec")
    user = msgspec.defstruct("user", [("id", int)])
    assert repr(msgspec.json.decode(b'{"id": 1, "other": 2}', type=user)) == "user(id=1)"
    for text in (b"{}", b'{"id": "1"}', b'{"id": 1.5}'):
        with pytest.raises(msgspec.ValidationError):
            msgspec.json.decode(text, type=user)


def test_reading_a_truncated_mmap_kills_the_process(tmp_path: Path) -> None:
    if sys.platform != "linux":
        pytest.skip("the signal depends on the system")
    path = tmp_path / "data"
    path.write_bytes(bytes(10 * mmap.PAGESIZE))
    code = (
        "import mmap, os, sys\n"
        "file = open(sys.argv[1], 'rb')\n"
        "data = mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ)\n"
        "os.truncate(sys.argv[1], 0)\n"
        "data[5 * mmap.PAGESIZE]\n"
    )
    environment = os.environ | {"PYTHONFAULTHANDLER": ""}
    result = subprocess.run([sys.executable, "-c", code, str(path)], env=environment)
    assert result.returncode == -signal.SIGBUS


INTERPRETER_POOL = """
import sys
from concurrent.futures import InterpreterPoolExecutor
from dataclasses import dataclass
from shapes import Shape

@dataclass
class Result:
    value: int

def in_script(value): return Result(value)
def in_module(value): return Shape(value)
def plain_dict(value): return {"value": value}

if __name__ == "__main__":
    with InterpreterPoolExecutor(1) as pool:
        print(pool.submit(globals()[sys.argv[1]], 1).result())
"""


def test_interpreters_cant_return_a_class_of_the_main_script(tmp_path: Path) -> None:
    script = tmp_path / "script.py"
    script.write_text(INTERPRETER_POOL)
    shapes = "from dataclasses import dataclass\n@dataclass\nclass Shape:\n    value: int\n"
    (tmp_path / "shapes.py").write_text(shapes)

    def run(kind: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, script, kind], capture_output=True, text=True)

    assert run("plain_dict").stdout == "{'value': 1}\n"
    assert run("in_module").stdout == "Shape(value=1)\n"
    assert "NotShareableError" in run("in_script").stderr


def test_a_zstandard_frame_names_its_dictionary() -> None:
    zstd = pytest.importorskip("compression.zstd")
    samples = [
        json.dumps({"id": i, "event": "order.paid", "ok": True}).encode() for i in range(999)
    ]
    dictionary = zstd.train_dict(samples, 1024)
    compressor = zstd.ZstdCompressor(zstd_dict=dictionary.as_digested_dict)
    packed = [compressor.compress(item, compressor.FLUSH_FRAME) for item in samples[:2]]
    assert zstd.get_frame_info(packed[1]).dictionary_id == dictionary.dict_id
    saved = zstd.ZstdDict(dictionary.dict_content)
    assert [zstd.decompress(item, zstd_dict=saved) for item in packed] == samples[:2]
    with pytest.raises(zstd.ZstdError):
        zstd.decompress(packed[0])


def test_a_zstandard_dictionary_contains_readable_samples() -> None:
    zstd = pytest.importorskip("compression.zstd")
    addresses = [f"user{i * 7919 % 9973}@example.com" for i in range(3000)]
    samples = [
        json.dumps({"email": address, "id": i}).encode() for i, address in enumerate(addresses)
    ]
    dictionary = zstd.train_dict(samples, 4096).dict_content
    assert sum(address.encode() in dictionary for address in addresses) > 10
