"""Wait for a child process that exits after 0.1 seconds, on 3.14 and on 3.15."""

import subprocess

BUILDS = ["py314", "gil", "ft"]
COMMAND = ["sleep", "0.1"]


def wait() -> int:
    return subprocess.Popen(COMMAND).wait()


def wait_with_timeout() -> int:
    return subprocess.Popen(COMMAND).wait(timeout=60)


def run_with_timeout() -> int:
    return subprocess.run(COMMAND, timeout=60).returncode


VARIANTS = {
    "process.wait()": wait,
    "process.wait(timeout=60)": wait_with_timeout,
    "subprocess.run(..., timeout=60)": run_with_timeout,
}

if __name__ == "__main__":
    import pyperf

    runner = pyperf.Runner()
    for name, func in VARIANTS.items():
        runner.bench_func(name, func)
