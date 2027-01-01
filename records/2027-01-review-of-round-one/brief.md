# How to review these notes

The folder `REVIEW` (given in your task) is a frozen copy of a repository of performance notes for CPython 3.15. Each note is a folder `techniques/<topic>/<name>` with a README.md (the claims and the results table) and a bench.py (the benchmark). `GUIDE.md` repeats the main claim of each note in one row. `AGENTS.md` has the rules that the notes should follow.

Your job is to find claims that are wrong, overstated or unsafe to follow. An earlier review of other notes in this repository found errors of these kinds, so look for them first:

1. **The best alternative is missing.** A note said that the standard library's base64 had "caught up" with packages, and no package had been measured. A package turned out to be 13 times faster. Ask for each note: what would an expert use here, including a well-known package, another function of the standard library, or plain simpler code?
2. **The data flatters one variant.** Lookup strings were the very same objects as the keys, so they never had to be compared. Values were small integers, which Python handles specially. All search texts began with the same characters. Hashes were computed before the timing.
3. **The variants don't do the same work**, or one does its setup outside the timing.
4. **The comparison holds only for one size, type or order of the data**, and the note states it as a general rule.
5. **The advice changes behavior** (errors, types, order, precision, thread safety, memory, other Python versions or platforms) and the note doesn't say so.
6. **A cause is stated as a fact**, and nothing shows it.
7. **The text or the GUIDE.md row says more than the table**, or a ratio in the text doesn't follow from the times.
8. **Wrong statements about Python 3.15.** Check them in https://docs.python.org/3.15/, or in the source with curl from https://raw.githubusercontent.com/python/cpython/3.15/ (for example `Objects/dictobject.c`, `Lib/json/encoder.py`).

## Rules

- Change nothing in `REVIEW`, and don't touch `REPOSITORY`. Write your own files only in your `OUT` folder.
- Do test your suspicions. Run short scripts with `uv run --no-project -q -p 3.15+gil python script.py`, or `-p 3.15t` for the free-threaded build. `--with <package>` adds a package.
- Other agents use the same four-core virtual machine at the same time, so timings are rough. Let the variants take turns, take the minimum or median of several rounds, and keep one script under about 20 seconds. Only an effect of 1.5 times or more, seen in two separate runs, counts as confirmed. Report anything smaller as a suspicion to be measured.
- Don't start other agents. Don't use the network for anything but documentation, source code and packages from PyPI.

## Report

Write `OUT/findings.md`, with the most serious finding first, and for each one:

- **Where:** the note, and the quoted sentence or code. Say if GUIDE.md repeats it.
- **Problem:** what is wrong, and for whom it matters.
- **Evidence:** your numbers with the script (saved in `OUT`), the lines of source or documentation, or the arithmetic.
- **Status:** confirmed, or suspicion.
- **Fix:** the changed text, or the variant to add to bench.py.

Don't pad the report. Leave out style, and leave out points that you checked and that turned out to be fine, but list at the end which notes have no findings. A wrong finding costs more than a missing one, so try to disprove each before you write it down. Return the same report as your final message.
