"""Use every API that GUIDE.md lists without a benchmark, so that each one is known to work.

These tests show that a feature exists and does what the guide says. They say nothing about speed.
"""

import asyncio
import bisect
import copy
import dataclasses
import dis
import functools
import gc
import hashlib
import heapq
import io
import itertools
import json
import math
import os
import subprocess
import sys
import threading
import time
import timeit
import tracemalloc
from array import array
from collections.abc import Iterator
from concurrent import interpreters
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from queue import Queue, ShutDown

import pytest


def python(*arguments: str, **environment: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *arguments],
        capture_output=True,
        text=True,
        env=os.environ | environment,
        check=True,
    )


# Language and interpreter


def test_lazy_import_defers_loading() -> None:
    show = "print('json' in sys.modules)"
    code = f"import sys\nlazy import json\n{show}\njson\n{show}"
    assert python("-c", code).stdout.split() == ["False", "True"]


def test_lazy_from_import_defers_loading() -> None:
    show = "print('json' in sys.modules)"
    code = f"import sys\nlazy from json import dumps\n{show}\ndumps\n{show}"
    assert python("-c", code).stdout.split() == ["False", "True"]


def test_lazy_modules_attribute_defers_a_plain_import() -> None:
    code = "import sys\n__lazy_modules__ = ['json']\nimport json\nprint('json' in sys.modules)"
    assert python("-c", code).stdout.strip() == "False"


def test_lazy_everywhere_hides_side_effects_and_a_filter_restores_them(tmp_path: Path) -> None:
    (tmp_path / "registry.py").write_text("NAMES = []\n")
    (tmp_path / "plugin.py").write_text("import registry\nregistry.NAMES.append('plugin')\n")
    (tmp_path / "main.py").write_text("import plugin\nimport registry\nprint(registry.NAMES)\n")
    (tmp_path / "filtered.py").write_text(
        "import sys\n"
        "eager = {'main', 'plugin'}\n"
        "sys.set_lazy_imports_filter(lambda importer, name, names: name not in eager)\n"
        "sys.set_lazy_imports('all')\n"
        "import main\n"
    )
    main, filtered = str(tmp_path / "main.py"), str(tmp_path / "filtered.py")
    assert python(main).stdout.strip() == "['plugin']"
    assert python("-X", "lazy_imports=all", main).stdout.strip() == "[]"
    assert python(filtered).stdout.strip() == "['plugin']"


def test_unpacking_in_a_comprehension() -> None:
    assert [*items for items in ([1, 2], [3])] == [1, 2, 3]
    assert {**item for item in ({"a": 1}, {"b": 2})} == {"a": 1, "b": 2}


def test_annotations_are_not_evaluated_until_someone_asks() -> None:
    def annotated(value: undefined_name) -> None:  # noqa: F821  # ty: ignore[unresolved-reference]
        pass

    with pytest.raises(NameError):
        annotated.__annotations__  # noqa: B018


def test_sentinel_has_a_readable_name() -> None:
    missing = sentinel("missing")
    assert repr(missing) == "missing"
    assert {"key": None}.get("key", missing) is None
    assert {}.get("key", missing) is missing


def test_template_string_keeps_values_apart() -> None:
    user = "O'Brien"
    template = t"SELECT * FROM user WHERE name = {user}"
    assert template.strings == ("SELECT * FROM user WHERE name = ", "")
    assert template.values == (user,)


def test_generic_syntax_is_evaluated_on_demand() -> None:
    type Later = undefined_name  # noqa: F821  # ty: ignore[unresolved-reference]

    def first[T](items: list[T]) -> T:
        return items[0]

    assert first([1, 2]) == 1
    with pytest.raises(NameError):
        Later.__value__  # noqa: B018


def test_optimize_removes_asserts() -> None:
    code = "assert False\nprint('ran')"
    assert python("-O", "-c", code).stdout.strip() == "ran"


def test_jit_status() -> None:
    code = "import sys; print(sys._jit.is_enabled() == sys._jit.is_available())"
    assert python("-c", code, PYTHON_JIT="1").stdout.strip() == "True"


def test_specialized_bytecode_is_visible() -> None:
    def add(numbers: list[int]) -> int:
        total = 0
        for number in numbers:
            total += number
        return total

    for _ in range(100):
        add([1, 2, 3])
    names = {instruction.opname for instruction in dis.get_instructions(add, adaptive=True)}
    assert "BINARY_OP_ADD_INT" in names


# Observability


def test_gc_reports_the_time_it_took() -> None:
    gc.collect()
    oldest = gc.get_stats()[2]
    assert oldest["duration"] > 0
    assert "candidates" in oldest


def test_importtime_reports_each_module_and_cached_ones() -> None:
    assert "json.decoder" in python("-X", "importtime", "-c", "import json").stderr
    assert "cached" in python("-X", "importtime=2", "-c", "import json; import json").stderr


def test_tracemalloc_compares_two_snapshots() -> None:
    tracemalloc.start()
    before = tracemalloc.take_snapshot()
    kept = [bytes(1000) for _ in range(100)]
    growth = tracemalloc.take_snapshot().compare_to(before, "lineno")
    tracemalloc.stop()
    assert len(kept) == 100
    assert any(entry.size_diff > 90_000 for entry in growth)


def test_monitoring_counts_calls_of_one_function() -> None:
    def watched() -> None:
        pass

    monitoring, calls = sys.monitoring, []
    tool = monitoring.PROFILER_ID
    monitoring.use_tool_id(tool, "test")
    try:
        monitoring.register_callback(
            tool, monitoring.events.PY_START, lambda code, offset: calls.append(code.co_name)
        )
        monitoring.set_local_events(tool, watched.__code__, monitoring.events.PY_START)
        watched()
        watched()
    finally:
        monitoring.free_tool_id(tool)
    assert calls == ["watched", "watched"]


def test_perf_support_writes_a_map_of_python_functions() -> None:
    if sys.platform != "linux":
        pytest.skip("needs Linux perf")
    code = (
        "import os, pathlib, sys\n"
        "def visible(): pass\n"
        "visible()\n"
        "path = pathlib.Path(f'/tmp/perf-{os.getpid()}.map')\n"
        "print('py::visible' in path.read_text())\n"
        "sys.deactivate_stack_trampoline()\n"
        "path.unlink()\n"
    )
    assert python("-X", "perf", "-c", code).stdout.strip() == "True"


SLEEPER = """
import asyncio
async def waits_here():
    print("ready", flush=True)
    await asyncio.sleep(60)
async def main():
    async with asyncio.TaskGroup() as group:
        group.create_task(waits_here(), name="slow task")
asyncio.run(main())
"""


@pytest.fixture
def sleeper() -> Iterator[subprocess.Popen[str]]:
    """A live process with a waiting task, which prints a line when it is ready."""
    command = [sys.executable, "-c", SLEEPER]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        assert process.stdout is not None
        process.stdout.readline()
        yield process
        process.kill()


def test_asyncio_can_show_the_tasks_of_a_live_process(sleeper: subprocess.Popen[str]) -> None:
    for command in ("ps", "pstree"):
        result = subprocess.run(
            [sys.executable, "-m", "asyncio", command, str(sleeper.pid)],
            capture_output=True,
            text=True,
        )
        if result.returncode:
            pytest.skip("not allowed to read another process here")
        assert "slow task" in result.stdout
        assert "waits_here" in result.stdout


def test_remote_exec_runs_a_script_in_a_live_process(tmp_path: Path) -> None:
    code = "import time\nprint('ready', flush=True)\nwhile True: time.sleep(0.01)"
    script, output = tmp_path / "script.py", tmp_path / "output"
    script.write_text(f"import os; open({str(output)!r}, 'w').write(str(os.getpid()))")
    with subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE) as process:
        assert process.stdout is not None
        process.stdout.readline()
        try:
            sys.remote_exec(process.pid, str(script))
            deadline = time.monotonic() + 10
            while not output.exists() or not output.read_text():
                assert time.monotonic() < deadline
                time.sleep(0.01)
        except PermissionError:
            pytest.skip("not allowed to write to another process here")
        finally:
            process.kill()
    assert output.read_text() == str(process.pid)


def test_timeit_accepts_a_target_time() -> None:
    assert "loop" in python("-m", "timeit", "--target-time", "0.01", "pass").stdout
    assert timeit.Timer("pass").autorange()[0] > 0


# Data and algorithms


def test_partial_placeholder_leaves_a_positional_gap() -> None:
    first_argument = functools.Placeholder
    split_once = functools.partial(str.split, first_argument, ",", 1)  # ty: ignore[invalid-argument-type]
    assert split_once("a,b,c") == ["a", "b,c"]


def test_a_heap_with_the_largest_item_on_top() -> None:
    heap = [1, 3, 2]
    heapq.heapify_max(heap)
    heapq.heappush_max(heap, 5)
    assert [heapq.heappop_max(heap) for _ in range(4)] == [5, 3, 2, 1]


def test_batched_and_pairwise() -> None:
    assert list(itertools.batched("abcde", 2, strict=False)) == [("a", "b"), ("c", "d"), ("e",)]
    assert list(itertools.pairwise("abc")) == [("a", "b"), ("b", "c")]


def test_half_precision_and_complex_arrays() -> None:
    assert len(array("e", [0.5, 1.5]).tobytes()) == 4
    assert list(array("Zd", bytes(32))) == [0j, 0j]
    assert list(array("Zf", bytes(16))) == [0j, 0j]


def test_bisect_searches_by_a_field() -> None:
    records = [("a", 1), ("b", 5), ("c", 9)]
    assert bisect.bisect_left(records, 5, key=lambda record: record[1]) == 1


def test_replace_changes_one_field_of_a_frozen_record() -> None:
    @dataclasses.dataclass(frozen=True)
    class Point:
        x: int
        y: int

    assert copy.replace(Point(1, 2), y=3) == Point(1, 3)


def test_integer_math_module() -> None:
    from math import integer

    assert (integer.gcd(12, 18), integer.comb(5, 2), integer.isqrt(17)) == (6, 10, 4)


def test_fused_multiply_add_rounds_once() -> None:
    x = 1 + 2**-30
    assert math.fma(x, x, -1 - 2**-29) == 2**-60
    assert x * x - 1 - 2**-29 == 0


def test_json_can_build_immutable_values() -> None:
    value = json.loads('{"a": [1, 2]}', object_pairs_hook=frozendict, array_hook=tuple)
    assert value == frozendict(a=(1, 2))
    assert {value: "usable as a key"}


# Concurrency


def test_map_buffersize_limits_how_far_ahead_it_reads() -> None:
    taken = []

    def source():
        for i in range(100):
            taken.append(i)
            yield i

    with ThreadPoolExecutor(2) as pool:
        results = pool.map(abs, source(), buffersize=4)
        next(results)
        assert len(taken) <= 6


@pytest.mark.parametrize("stop", ["terminate_workers", "kill_workers"])
def test_process_pool_can_stop_a_worker_that_hangs(stop: str) -> None:
    pool = ProcessPoolExecutor(1)
    assert pool.submit(abs, -1).result() == 1
    hanging = pool.submit(time.sleep, 600)
    while not hanging.running():
        time.sleep(0.01)
    getattr(pool, stop)()
    with pytest.raises(BrokenProcessPool):
        hanging.result(timeout=30)


def test_interpreters_exchange_objects_through_a_queue() -> None:
    interpreter = interpreters.create()
    queue = interpreters.create_queue()
    interpreter.prepare_main(queue=queue)
    interpreter.exec("queue.put(sum(range(10)))")
    assert queue.get() == 45
    interpreter.close()


def test_queue_shutdown_releases_waiting_consumers() -> None:
    queue: Queue[int] = Queue()
    released = []

    def consume() -> None:
        try:
            queue.get()
        except ShutDown:
            released.append(True)

    consumer = threading.Thread(target=consume)
    consumer.start()
    queue.shutdown()
    consumer.join()
    assert released == [True]


def test_concurrent_tee_gives_every_thread_every_value() -> None:
    left, right = threading.concurrent_tee(iter(range(1000)))
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(sum, [left, right])) == [499_500, 499_500]


def test_synchronized_iterator_guards_a_generator_function() -> None:
    @threading.synchronized_iterator
    def numbers():
        yield from range(10_000)

    shared = numbers()
    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(lambda _: sum(shared), range(4))) == sum(range(10_000))


def test_task_group_can_be_cancelled() -> None:
    async def first_wins() -> bool:
        async with asyncio.TaskGroup() as group:
            slow = group.create_task(asyncio.sleep(60))
            await asyncio.sleep(0)
            group.cancel()
        return slow.cancelled()

    assert asyncio.run(first_wins())


def test_task_group_with_a_deadline() -> None:
    async def too_slow() -> str:
        try:
            async with asyncio.timeout(0.01), asyncio.TaskGroup() as group:
                group.create_task(asyncio.sleep(60))
        except TimeoutError:
            return "timed out"
        return "finished"

    assert asyncio.run(too_slow()) == "timed out"


def test_process_cpu_count_is_at_most_the_machine_count() -> None:
    assert 0 < (os.process_cpu_count() or 0) <= (os.cpu_count() or 0)


# Files


def test_file_digest(tmp_path: Path) -> None:
    path = tmp_path / "data"
    path.write_bytes(b"data")
    with open(path, "rb") as file:
        assert hashlib.file_digest(file, "sha256").digest() == hashlib.sha256(b"data").digest()


def test_read_into_an_existing_buffer(tmp_path: Path) -> None:
    path, buffer = tmp_path / "data", bytearray(8)
    path.write_bytes(b"data")
    descriptor = os.open(path, os.O_RDONLY)
    try:
        assert os.readinto(descriptor, buffer) == 4
    finally:
        os.close(descriptor)
    assert buffer.startswith(b"data")


def test_path_copy_and_move(tmp_path: Path) -> None:
    (tmp_path / "tree").mkdir()
    (tmp_path / "tree" / "file").write_text("text", encoding="utf-8")
    copied = (tmp_path / "tree").copy(tmp_path / "copy")
    assert (copied / "file").read_text(encoding="utf-8") == "text"
    moved = copied.move(tmp_path / "moved")
    assert (moved / "file").exists()
    assert not copied.exists()


def test_path_info_keeps_the_file_type_from_the_listing(tmp_path: Path) -> None:
    (tmp_path / "file").write_bytes(b"data")
    (path,) = tmp_path.iterdir()
    path.unlink()
    assert path.info.is_file()
    assert not path.is_file()


def test_statx_returns_the_fields_you_ask_for(tmp_path: Path) -> None:
    if not hasattr(os, "statx"):
        pytest.skip("needs Linux")
    (tmp_path / "file").write_bytes(b"data")
    assert os.statx(tmp_path / "file", os.STATX_SIZE).stx_size == 4


def test_bytearray_resize() -> None:
    buffer = bytearray(b"abcdef")
    buffer.resize(3)
    assert buffer.take_bytes() == b"abc"


def test_gzip_defaults_to_level_6() -> None:
    import gzip
    import inspect

    assert inspect.signature(gzip.compress).parameters["compresslevel"].default == 6
    with io.BytesIO() as file, gzip.GzipFile(fileobj=file, mode="wb") as archive:
        archive.write(b"data")


def test_sqlite_autocommit_attribute() -> None:
    sqlite3 = pytest.importorskip("sqlite3")
    database = sqlite3.connect(":memory:", autocommit=False)
    assert database.in_transaction
    database.close()


def test_sqlite_wal_mode_stays_in_the_file_and_synchronous_does_not(tmp_path: Path) -> None:
    sqlite3 = pytest.importorskip("sqlite3")

    def settings(*statements: str) -> tuple[str, int]:
        database = sqlite3.connect(tmp_path / "app.db")
        for statement in statements:
            database.execute(statement)
        (journal,) = database.execute("PRAGMA journal_mode").fetchone()
        (synchronous,) = database.execute("PRAGMA synchronous").fetchone()
        database.close()
        return journal, synchronous

    assert settings("CREATE TABLE t (x)") == ("delete", 2)
    assert settings("PRAGMA journal_mode=WAL", "PRAGMA synchronous=NORMAL") == ("wal", 1)
    assert settings() == ("wal", 2)


def test_sqlite_settings_need_autocommit_when_transactions_open_by_themselves(
    tmp_path: Path,
) -> None:
    sqlite3 = pytest.importorskip("sqlite3")
    database = sqlite3.connect(tmp_path / "app.db", autocommit=False)
    for statement in ("PRAGMA journal_mode=WAL", "PRAGMA synchronous=NORMAL"):
        with pytest.raises(sqlite3.OperationalError, match="inside a transaction|within a trans"):
            database.execute(statement)
    database.autocommit = True
    assert database.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    database.execute("PRAGMA synchronous=NORMAL")
    database.autocommit = False
    assert database.execute("PRAGMA synchronous").fetchone() == (1,)
    database.close()


def test_sqlite_commits_survive_a_killed_process_with_synchronous_normal(tmp_path: Path) -> None:
    sqlite3 = pytest.importorskip("sqlite3")
    path = tmp_path / "app.db"
    code = (
        "import os, signal, sqlite3, sys\n"
        "database = sqlite3.connect(sys.argv[1])\n"
        "database.execute('PRAGMA journal_mode=WAL')\n"
        "database.execute('PRAGMA synchronous=NORMAL')\n"
        "database.execute('CREATE TABLE t (x)')\n"
        "for i in range(100):\n"
        "    with database: database.execute('INSERT INTO t VALUES (?)', (i,))\n"
        "os.kill(os.getpid(), signal.SIGKILL)\n"
    )
    result = subprocess.run([sys.executable, "-c", code, str(path)])
    assert result.returncode == -9
    database = sqlite3.connect(path)
    assert database.execute("SELECT count(*) FROM t").fetchone() == (100,)
    database.close()
