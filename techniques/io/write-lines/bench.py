"""Write 20,000 short lines to a text file."""

import tempfile
from pathlib import Path

LINES = [f"user{i},active,{i * 7919 % 1000}" for i in range(20_000)]
FOLDER = tempfile.TemporaryDirectory()
PATH = Path(FOLDER.name) / "out.csv"


def with_print() -> int:
    with open(PATH, "w", encoding="utf-8") as file:
        for line in LINES:
            print(line, file=file)
    return PATH.stat().st_size


def with_write() -> int:
    with open(PATH, "w", encoding="utf-8") as file:
        for line in LINES:
            file.write(line + "\n")
    return PATH.stat().st_size


def with_writelines() -> int:
    with open(PATH, "w", encoding="utf-8") as file:
        file.writelines(line + "\n" for line in LINES)
    return PATH.stat().st_size


def with_join() -> int:
    with open(PATH, "w", encoding="utf-8") as file:
        file.write("\n".join(LINES) + "\n")
    return PATH.stat().st_size


def with_flush() -> int:
    with open(PATH, "w", encoding="utf-8") as file:
        for line in LINES:
            print(line, file=file, flush=True)
    return PATH.stat().st_size


VARIANTS = {
    "file.write(line) in a loop": with_write,
    "print(line, file=file)": with_print,
    "print(line, file=file, flush=True)": with_flush,
    "file.writelines(...)": with_writelines,
    'file.write("\\n".join(lines))': with_join,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)
