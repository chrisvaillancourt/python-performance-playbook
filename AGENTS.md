# AGENTS.md

A personal collection of techniques for writing fast Python on CPython 3.15. The reader is an experienced Python developer who wants to know what to do, how much it helps, and when it doesn't. Every performance claim here is measured by code in this repository or linked to a primary source.

## Layout

- `techniques/<topic>/<name>/README.md`: the note. `bench.py` beside it: the benchmark.
- `README.md`: the index. Every technique has a row in it.
- `GUIDE.md`: everything on one page, for people and agents. Every technique is linked from it, and each ratio in its tables must appear in the linked note.
- `BACKLOG.md`: claims waiting to be tested. They are leads, not facts.
- `scripts/bench.py`: runs a benchmark on each build and prints the results table.
- `case-studies/<name>/`: a whole program that was made faster step by step, with its tests.
- `tests/test_techniques.py`: checks that a technique's variants return the same value, and that its note is complete and indexed.
- `tests/test_guide_apis.py`: uses each API that `GUIDE.md` lists without a benchmark.

## Add a technique

1. Check the feature against the 3.15 docs, because training data may predate the release. If docs.python.org is blocked, the source is at `https://raw.githubusercontent.com/python/cpython/3.15/Doc/` (for example `whatsnew/3.15.rst`), and PEPs are at `https://raw.githubusercontent.com/python/peps/main/peps/pep-0810.rst`.
2. Copy the closest existing technique folder. `bytes/take-bytes` times a function; `startup/lazy-imports` times a fresh interpreter.
3. Write `bench.py`. `VARIANTS` maps a label to a function that takes no arguments, and the first entry is the baseline. Import pyperf only under `if __name__ == "__main__":`, so the tests can load the file without it.
   - `CASES` in place of `VARIANTS` maps a case, such as a data size, to its own dict of variants. Copy the main block from `collections/membership`.
   - `BUILDS = ["py314", "gil", "ft"]` picks the builds and compares each variant with itself on the first one. Use it to compare versions of Python.
   - `MEASURE_MEMORY = True` adds a table of the memory each variant allocates.
   - Third-party packages go in a `# /// script` block at the top of the file, as in `numbers/numpy`, and in the dev dependencies for the type checker.
   - `GIL_ONLY = ["orjson>=3.13"]` names packages without a free-threaded wheel, instead of the script block. Leave their variants out when the import fails, as in `io/json-encoders`.
4. Run `uv run scripts/bench.py <folder>` and paste its whole output, including the line that names the machine, under `## Results`. Use `--fast` only while iterating. With many cases, `--min-time 0.05` halves the run and is good enough to publish.
5. Write the note with the same headings as the existing ones. Say when not to use the technique.
6. Add the row to `README.md`, a row to the matching table in `GUIDE.md`, and check the item off in `BACKLOG.md`.

A claim that turns out false or too small to matter is worth a note too, especially when it is common advice. Record it the same way and say so in the first sentence.

## Measure honestly

- The baseline is what a competent developer would write today, not a strawman. Include the best alternative that doesn't need the new feature.
- Use realistic data sizes. If the winner changes with size, show the crossover.
- Run one benchmark at a time, with nothing else running. Timings from parallel runs are worthless.
- Report what the table shows. "Within noise" means no claim. Cloud VMs are shared and have 4 vCPUs, so rerun any difference under about 10% before stating it, and leave thread scaling past 4 threads unmeasured there.
- Label numbers from release notes, PEPs or blog posts as theirs, with a link. Never present them as measured here.
- `scripts/bench.py` checks that the JIT and the GIL are in the state each row claims. If you run pyperf directly, pass `--inherit-environ PYTHON_JIT`; without it the workers silently run with the JIT off.

## Commands

```sh
uv run pytest -q
uv run --no-project -p 3.15t --with pytest pytest -q    # same tests, free-threaded
uv run ruff check . && uv run ruff format --check .
uv run ty check
```

Run all of them before you commit. Run Python through `uv run`, and add packages with `uv add`, not pip.

## Delivery

- Work on a branch and open a pull request against `main`, one topic per PR. Don't push to `main` or merge.
- In a cloud session `gh pr` and `gh issue` fail because the proxy blocks GraphQL. Use the built-in GitHub tools or `gh api repos/{owner}/{repo}/pulls`.
- No AI attribution in commits or PR text. Commit subjects are imperative and sentence case, with no prefix.
- Write in American English, in plain sentences. Don't change git remotes, auth or signing.
- End with a message that stands alone: what you added, what the measurements showed, and what you couldn't verify.
