"""Compile the kernels with each tool. The output goes to a folder that git ignores.

uv run --no-project -p 3.15+gil --with-requirements bench.py build.py    # shows the build times
"""

import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys
import sysconfig
import time
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).parent
SUFFIX = importlib.machinery.EXTENSION_SUFFIXES[0]  # Names the Python version and the build.
OUTPUT = HERE / "build" / SUFFIX.split(".")[1]
HEADER = """
int edit_distance(const wchar_t *a, size_t height, const wchar_t *b, size_t width);
double largest_drop(const double *prices, size_t count);
long clamp(long value, long low, long high);
"""


def run(*command: str) -> None:
    subprocess.run(command, cwd=OUTPUT, check=True, capture_output=True)


def compile_c(source: str, target: str) -> None:
    include = sysconfig.get_path("include")
    run(*"cc -O2 -shared -fPIC".split(), f"-I{include}", source, "-o", target)


def cython(source: str, module: str) -> None:
    target = f"{module}{Path(source).suffix}"
    shutil.copy(HERE / source, OUTPUT / target)
    run(sys.executable, "-m", "cython", "-3", target)
    compile_c(f"{module}.c", f"{module}{SUFFIX}")


def mypyc(source: str, module: str) -> None:
    shutil.copy(HERE / source, OUTPUT / f"{module}.py")
    run(sys.executable, "-m", "mypyc", f"{module}.py")
    (OUTPUT / f"{module}.py").unlink()  # Otherwise nothing shows which of the two was imported.


def cffi() -> None:
    import cffi

    builder = cffi.FFI()
    builder.cdef(HEADER)
    builder.set_source("with_cffi", (HERE / "kernels.c").read_text(), extra_compile_args=["-O2"])
    builder.compile(tmpdir=str(OUTPUT))


STEPS: dict[str, Callable[[], None]] = {
    "cython_unchanged": lambda: cython("kernels.py", "cython_unchanged"),
    "cython_typed": lambda: cython("typed_cython.pyx", "cython_typed"),
    "mypyc_unchanged": lambda: mypyc("kernels.py", "mypyc_unchanged"),
    "mypyc_typed": lambda: mypyc("typed_mypyc.py", "mypyc_typed"),
    "with_cffi": cffi,
    "library.so": lambda: compile_c(str(HERE / "kernels.c"), "library.so"),
}


def build(name: str) -> Path:
    """Build one module unless that has been done, and return the compiled file."""
    pattern = name if name.endswith(".so") else f"{name}.*.so"
    sources = [HERE / source for source in ("kernels.py", "kernels.c", "build.py")]
    sources += [HERE / "typed_cython.pyx", HERE / "typed_mypyc.py"]
    newest = max(source.stat().st_mtime for source in sources)
    if not any(path.stat().st_mtime > newest for path in OUTPUT.glob(pattern)):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        STEPS[name]()
    return next(OUTPUT.glob(pattern))


def load(name: str) -> ModuleType:
    path = build(name)
    specification = importlib.util.spec_from_file_location(name, path)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


if __name__ == "__main__":
    shutil.rmtree(OUTPUT, ignore_errors=True)
    for name in STEPS:
        start = time.perf_counter()
        path = build(name)
        took = time.perf_counter() - start
        print(f"{name}: {took:.1f} s, {os.path.getsize(path) / 1024:.0f} KiB")
