"""Check statements in the notes that are about behavior, not speed."""

import asyncio
import copy
import datetime
import decimal
import dis
import enum
import gc
import gzip
import json
import math
import mmap
import os
import signal
import subprocess
import sys
import threading
import uuid
import weakref
import zlib
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cache, cached_property, lru_cache
from itertools import batched
from pathlib import Path
from typing import Any, NamedTuple, Protocol, runtime_checkable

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


def test_zstandard_finds_damage_only_with_a_checksum() -> None:
    zstd = pytest.importorskip("compression.zstd")
    data = b"".join([b"%d user%d %d\n" % (i, i * 7919 % 997, i * i % 1009) for i in range(2000)])
    checksum: dict[int, int] = {zstd.CompressionParameter.checksum_flag: 1}

    def unnoticed(packed: bytes, decompress: Callable[[bytes], bytes]) -> int:
        """Flip one bit at a time, and count how often wrong data comes out without an error."""
        count = 0
        for position in range(0, len(packed), 50):
            damaged = bytearray(packed)
            damaged[position] ^= 1
            try:
                count += decompress(bytes(damaged)) != data
            except zstd.ZstdError, EOFError, OSError, zlib.error:
                pass
        return count

    assert unnoticed(gzip.compress(data), gzip.decompress) == 0
    assert unnoticed(zstd.compress(data), zstd.decompress) > 0
    assert unnoticed(zstd.compress(data, options=checksum), zstd.decompress) == 0


@pytest.mark.parametrize(
    ("options", "rows_left"),
    [
        ({}, 0),
        ({"autocommit": False}, 0),
        ({"autocommit": True}, 2),
        ({"isolation_level": None}, 2),
    ],
)
def test_sqlite_with_block_needs_a_connection_that_opens_transactions(
    options: dict[str, Any], rows_left: int
) -> None:
    sqlite3 = pytest.importorskip("sqlite3")
    database = sqlite3.connect(":memory:", **options)
    database.execute("CREATE TABLE t (x INTEGER CHECK (x < 3))")
    database.commit()
    with pytest.raises(sqlite3.IntegrityError), database:
        database.executemany("INSERT INTO t VALUES (?)", [(1,), (2,), (3,)])
    assert database.execute("SELECT count(*) FROM t").fetchone() == (rows_left,)
    database.close()


@pytest.mark.parametrize(("journal", "readers_work"), [("delete", False), ("wal", True)])
def test_sqlite_connections_fail_while_a_large_transaction_is_open(
    journal: str, readers_work: bool, tmp_path: Path
) -> None:
    sqlite3 = pytest.importorskip("sqlite3")
    path = tmp_path / "app.db"
    writer, other = sqlite3.connect(path), sqlite3.connect(path)
    assert other.execute("PRAGMA busy_timeout").fetchall() == [(5000,)]
    writer.execute(f"PRAGMA journal_mode={journal}")
    writer.execute("CREATE TABLE t (x)")
    writer.commit()
    writer.execute("PRAGMA cache_size=10")
    other.execute("PRAGMA busy_timeout=10")

    writer.execute("INSERT INTO t VALUES (1)")
    assert other.execute("SELECT count(*) FROM t").fetchall() == [(0,)]
    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        other.execute("INSERT INTO t VALUES (2)")

    writer.executemany("INSERT INTO t VALUES (?)", [("x" * 1000,)] * 1000)
    if readers_work:
        assert other.execute("SELECT count(*) FROM t").fetchall() == [(0,)]
    else:
        with pytest.raises(sqlite3.OperationalError, match="database is locked"):
            other.execute("SELECT count(*) FROM t").fetchall()
    writer.close()
    other.close()


class Node:
    """Refers to itself, so only the garbage collector can free it."""

    def __init__(self) -> None:
        self.me = self


def test_frozen_garbage_is_never_collected() -> None:
    """Why the note on pausing the collector calls gc.collect() before gc.freeze()."""
    gc.disable()
    try:
        lost = weakref.ref(Node())
        gc.freeze()
        gc.collect()
        assert lost() is not None
        gc.unfreeze()
        gc.collect()
        assert lost() is None
    finally:
        gc.unfreeze()
        gc.enable()


def failing_source() -> Iterator[int]:
    yield from range(450)
    raise OSError("connection lost")


def test_only_one_thread_sees_the_error_of_a_shared_iterator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    errors: list[object] = []
    monkeypatch.setattr(threading, "excepthook", lambda args: errors.append(args.exc_type))
    handled: list[int] = []
    batches = threading.serialize_iterator(batched(failing_source(), 200, strict=False))

    def worker() -> None:
        for batch in batches:
            handled.extend(batch)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == [OSError]
    assert len(handled) == 400  # The 50 rows of the unfinished batch are lost.


def test_map_raises_the_error_of_its_source_before_it_returns_finished_results() -> None:
    handled, results = [], []
    with ThreadPoolExecutor(4) as pool, pytest.raises(OSError, match="connection lost"):
        batches = batched(failing_source(), 200, strict=False)
        for result in pool.map(handled.append, batches, buffersize=8):
            results.append(result)
    assert len(handled) == 2
    assert results == []


@pytest.mark.skipif(sys.version_info < (3, 14), reason="eager_start is new in 3.14")
def test_uvloop_ignores_the_eager_task_factory() -> None:
    uvloop = pytest.importorskip("uvloop")

    async def order_of_events(**options: Any) -> list[str]:
        events = []

        async def job() -> None:
            events.append("task")

        task = asyncio.create_task(job(), **options)
        events.append("next line")
        await task
        return events

    async def with_factory() -> list[str]:
        asyncio.get_running_loop().set_task_factory(asyncio.eager_task_factory)
        return await order_of_events()

    assert asyncio.run(with_factory()) == ["task", "next line"]
    assert uvloop.run(with_factory()) == ["next line", "task"]
    assert uvloop.run(order_of_events(eager_start=True)) == ["task", "next line"]


POOL_WITHOUT_GUARD = """
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

def double(x):
    return x * 2

with ProcessPoolExecutor(1, get_context("forkserver")) as pool:
    print(list(pool.map(double, [1])))
"""


def test_a_process_pool_needs_the_main_check(tmp_path: Path) -> None:
    script = tmp_path / "script.py"
    script.write_text(POOL_WITHOUT_GUARD)
    result = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=60)
    assert result.returncode != 0
    assert "BrokenProcessPool" in result.stderr


def test_min_is_no_replacement_for_any_with_nan() -> None:
    numbers = [math.nan, -1.0]
    assert any(x < 0 for x in numbers)
    assert not min(numbers) < 0
    assert min([], default=0) == 0


def test_sum_rounds_better_than_a_loop() -> None:
    total = 0.0
    for x in [0.1] * 10:
        total += x
    assert total != 1.0
    assert sum([0.1] * 10) == math.sumprod([0.1] * 10, [1.0] * 10) == 1.0


def test_braces_around_names_build_a_set_for_each_test() -> None:
    def names(code: str) -> set[str]:
        return {step.opname for step in dis.get_instructions(compile(code, "", "eval"))}

    assert "BUILD_SET" in names("x in {GET, HEAD}")
    assert "BUILD_SET" not in names("x in {'GET', 'HEAD'}")


def test_only_plain_enum_members_hash_with_python_code() -> None:
    assert enum.StrEnum("Text", ["A"]).__hash__ is str.__hash__
    assert enum.IntEnum("Number", ["A"]).__hash__ is int.__hash__
    assert enum.Enum("Plain", ["A"]).__hash__ is enum.Enum.__hash__


def test_a_for_loop_reaches_items_that_are_appended_on_the_way() -> None:
    nodes = [3]
    for node in nodes:
        nodes.extend([node - 1] if node else [])
    assert nodes == [3, 2, 1, 0]


def test_named_tuples_of_different_types_are_the_same_key() -> None:
    class UserKey(NamedTuple):
        id: int

    class OrderKey(NamedTuple):
        id: int

    @dataclass(frozen=True)
    class FrozenUserKey:
        id: int

    @dataclass(frozen=True)
    class FrozenOrderKey:
        id: int

    names: dict[tuple, str] = {OrderKey(1): "order"}
    assert names[UserKey(1)] == "order"
    assert FrozenUserKey(1) not in {FrozenOrderKey(1): "order"}


def test_copies_of_a_dict_share_its_values() -> None:
    rates = json.loads('{"de": 0.19}')
    for copied in (dict(rates), copy.deepcopy(rates)):
        assert copied["de"] is rates["de"]
    assert json.loads('{"de": 0.19}')["de"] is not rates["de"]


def test_a_protocol_looks_at_each_object_that_does_not_match() -> None:
    @runtime_checkable
    class HasTotal(Protocol):
        def total(self) -> float: ...

    class Order:
        total: Callable[[], float]

    first, second = Order(), Order()
    assert not isinstance(first, HasTotal)
    second.total = lambda: 1.0  # so Python can't remember the no for the class
    assert isinstance(second, HasTotal)


def test_zstandard_needs_a_size_and_reads_one_frame() -> None:
    zstd, zstandard = pytest.importorskip("compression.zstd"), pytest.importorskip("zstandard")
    decompress = zstandard.ZstdDecompressor().decompress
    compressor = zstd.ZstdCompressor()
    first, second = [compressor.compress(text, compressor.FLUSH_FRAME) for text in (b"a", b"b")]
    assert zstd.decompress(first + second) == b"ab"
    assert decompress(first + second) == b"a"
    stream = compressor.compress(b"a") + compressor.flush()
    with pytest.raises(zstandard.ZstdError):
        decompress(stream)
    assert decompress(stream, max_output_size=10) == b"a"


def python(code: str, *options: str) -> str:
    command = [sys.executable, *options, "-c", code]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def test_a_cache_doesnt_tell_equal_arguments_apart() -> None:
    def scale(x: float, factor: int) -> float:
        return x * factor

    for decorate, kind in ((cache, int), (lru_cache(typed=True), float)):
        cached = decorate(scale)
        cached(2, 3)
        assert type(cached(2.0, 3)) is kind


def test_slots_rule_out_cached_property_and_only_frozen_can_be_hashed() -> None:
    @dataclass(slots=True)
    class Slotted:
        x: int

        @cached_property
        def double(self) -> int:
            return self.x * 2

    with pytest.raises(TypeError):
        Slotted(1).double  # noqa: B018
    with pytest.raises(TypeError):
        hash(Slotted(1))

    @dataclass(slots=True, frozen=True)
    class Frozen:
        x: int

    assert hash(Frozen(1)) == hash(Frozen(1))


@pytest.mark.parametrize(
    ("code", "loaded"),
    [
        ("def f(x: decimal.Decimal): ...", False),
        ("from dataclasses import dataclass\n@dataclass\nclass C:\n    x: decimal.Decimal", True),
        ("from typing import NamedTuple\nclass C(NamedTuple):\n    x: decimal.Decimal", True),
        ("from typing import TypedDict\nclass C(TypedDict):\n    x: decimal.Decimal", True),
    ],
)
def test_some_classes_load_lazy_imports_of_their_annotations(code: str, loaded: bool) -> None:
    script = f"import sys\nlazy import decimal\n{code}\nprint('decimal' in sys.modules)"
    assert python(script) == str(loaded)


def test_lazy_imports_everywhere_get_past_suppress_but_not_past_try() -> None:
    failing = "import not_there_at_all"
    with_suppress = f"from contextlib import suppress\nwith suppress(ImportError):\n    {failing}\n"
    use = "try:\n    not_there_at_all\nexcept Exception as error:\n    print(type(error).__name__)"
    lazy = ["-X", "lazy_imports=all"]
    assert python(with_suppress + use) == "NameError"
    assert python(with_suppress + use, *lazy) == "ModuleNotFoundError"
    in_try = f"try:\n    {failing}\nexcept ImportError:\n    print('caught')"
    assert python(in_try, *lazy) == "caught"


def test_the_filter_makes_explicit_lazy_imports_eager() -> None:
    script = "import sys\n{}\nlazy import decimal\nprint('decimal' in sys.modules)"
    assert python(script.format("")) == "False"
    assert python(script.format("sys.set_lazy_imports_filter(lambda *args: False)")) == "True"
