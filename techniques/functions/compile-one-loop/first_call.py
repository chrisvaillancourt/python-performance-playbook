"""How long Numba takes to load and to compile, and what other flags do to the C version.

uv run --no-project -p 3.15+gil --with-requirements bench.py --with numba first_call.py
"""

import ctypes
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path


def best(run: Callable[[], object], rounds: int = 2000) -> float:
    times = []
    for _ in range(rounds):
        start = time.perf_counter()
        run()
        times.append(time.perf_counter() - start)
    return min(times) * 1e6


def main() -> None:
    start = time.perf_counter()
    import numba  # noqa: F401  # ty: ignore[import-not-found]

    print(f"import numba: {time.perf_counter() - start:.2f} s")
    import bench

    functions = bench.with_numba()
    start = time.perf_counter()
    functions["largest_drop"](bench.NUMPY_PRICES)
    print(f"first call of largest_drop: {time.perf_counter() - start:.2f} s")
    start = time.perf_counter()
    bench.edit_distance_numba(bench.A, bench.B)
    print(f"first call of edit_distance: {time.perf_counter() - start:.2f} s")

    address, length = bench.PRICE_ARRAY.buffer_info()
    for flags in ("-O2", "-O3", "-O3 -march=native", "-O3 -march=native -ffast-math"):
        with tempfile.TemporaryDirectory() as folder:
            library = str(Path(folder) / "kernels.so")
            source = Path(__file__).with_name("kernels.c")
            command = ["cc", *flags.split(), "-shared", "-fPIC", source, "-o", library]
            subprocess.run(command, check=True)
            c = ctypes.CDLL(library)
        c.largest_drop.restype = ctypes.c_double
        c.largest_drop.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        c.edit_distance.argtypes = [ctypes.c_wchar_p, ctypes.c_size_t] * 2
        drop = best(lambda c=c: c.largest_drop(address, length))
        distance = best(lambda c=c: c.edit_distance(bench.A, len(bench.A), bench.B, len(bench.B)))
        print(f"{flags}: largest_drop {drop:.1f} µs, edit_distance {distance:.1f} µs")


if __name__ == "__main__":
    main()
