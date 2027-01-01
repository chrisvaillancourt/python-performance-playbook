# Review of the tools and rules

Everything below was run in scratch clones of the frozen copy. The frozen copy itself is unchanged, and the repository wasn't touched. `SCRATCH/reviews/tools/fixes.patch` fixes findings 1, 2, 3, 5 to 11 and the code part of 4. It applies to the copy with `patch -p1`. With it, all 341 tests, ruff and ty pass. I repeated the main failing case of each with the fix, except 10. `AGENTS.md`, the docstrings and `.gitattributes` are not in the patch: their wording is under 4, 12 and 13.

**Fix 1 to 5 before merging.** 1, 2, 4 and 5 lose or hide results without an error, and 3 makes a note cite a script that shows the opposite.

## Serious

### 1. `--write` replaces the Apple M3 Max table. Confirmed
`bytes/take-bytes` and `startup/lazy-imports` hold two outputs: first the M3 Max, then the cloud VM. `put_into_note` always replaces the first.

```
$ uv run scripts/bench.py techniques/bytes/take-bytes --write --min-time 0.001
$ git diff          # all nine M3 Max rows are removed, for example
-| default | `buffer.take_bytes()` | 18.7 µs ±7% | 1.70× faster |
$ grep '^CPython 3' techniques/bytes/take-bytes/README.md
CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.10GHz, 4 cores, ... 2027-01-01, full run, 1 ms timings. ...
CPython 3.15.3 on Intel(R) Xeon(R) Processor @ 2.30GHz, 4 cores, ... 2026-12-30, full run, 50 ms timings.
```
- All 341 tests still pass, because "1.70×" is also in the note's first paragraph. `test_every_note_can_take_a_new_table` finds the table with the same rule as the code, so it can't notice.
- The example in `README.md`, `techniques/bytes/* --write --skip-done`, does exactly this.
- `AGENTS.md` names both folders as the ones to copy. I followed steps 2, 3, 5 and 8 literally for a new note `bytes/count-bytes`. It got its own table, and below it the 2.30 GHz table of take-bytes. The tests passed.

**Fix (in the patch):** look only inside `## Results`, replace the output from the same machine, and refuse if there are several and none is from this machine. On a cloud VM with yet another CPU it therefore refuses for these two notes, and the table has to be pasted by hand. The test now checks that the tables of other machines stay. In `AGENTS.md`, step 2: "Delete the copied results."

### 2. `--write --skip-done` reports "done" and leaves the old table. Confirmed
"Done" means that `runs/` has such a run, not that the table is in the note.
```
$ bench.py techniques/zz/fewer --build gil --min-time 0.001                       # only looks
$ bench.py techniques/zz/fewer --build gil --min-time 0.001 --write --skip-done
zz/fewer: done on 2027-01-01T02:00Z        (exit 0)
$ grep 'CPython 3' README.md
CPython 3.15.3 on OLD ...
```
The same happens after a failure behind `save_run`. I tried a note without `## Results` and a failing memory measurement: the second call says "done", exit 0.

**Fix (in the patch):** build the report first, save it in the run, and let `--write --skip-done` put the newest matching saved report into the note. That also publishes an earlier run without measuring again. The price: if the memory measurement fails, the timings of that run aren't saved.

### 3. `operations.py` shows the opposite of what the note says about it. Confirmed
The note says that in this script "reading and writing `d[key]` were the only common ones that clearly got slower with the JIT". In three runs in a row they got faster:
```
| `d[x]`     | 14.7 ns | 10.6 ns | 1.39× faster |     (1.39×, 1.65× in the other two)
| `d[x] = x` | 15.2 ns | 10.9 ns | 1.40× faster |     (1.39×, 1.56×)
```
The functions of `bench.py` still show the loss on this machine, minutes later: 0.81×, 0.81× and 0.96× for reading, 0.69× three times for writing. The difference is the scope of the dict. `operations.py` uses a global `d`, `bench.py` a local name. The same loop with only that changed, in the two runs of three that had steady timings: local 0.82× for reading and 0.68× and 0.73× for writing, global 1.13× to 2.41× and 1.39×. In the third run, other programs disturbed the writes.

**Fix (in the patch):** `operations.py` passes the objects as default arguments, so they are local. Then `d[x] = x` and `d[x]` are 1.45× to 1.77× slower and stand near the top in two of two runs, and `d.get(x)`, `x in d` and `items[x]` are faster, as the note says. `floats[x] += 1.0` and `by_tuple[1, 2]` are slower too, and they are the same operation.

**Also change the note:** it should say "a dict in a local variable". With a global dict the JIT made the same operation faster. `jit-real-programs` repeats the claim in "`d[key]` in the hottest loop".

### 4. "Take either side" throws away text from the other branch. Confirmed
Two branches each added a note with the same `order`, and each added a sentence elsewhere in `GUIDE.md`. Git conflicted only in the tables and merged both sentences. Then, as the docstring and `AGENTS.md` say:
```
$ git checkout --ours GUIDE.md README.md && uv run scripts/guide.py && uv run scripts/guide.py --check     # exit 0
prose A: 1  prose B: 0
```
Both rows are there, but branch B's sentence is gone and no test notices. Running `guide.py` on the conflicted files directly fails with the misleading "no table in GUIDE.md or README.md is called Collections and algorithms, Techniques".

**Fix (code in the patch):** let `TABLE` accept any line up to `<!-- end -->`, so that the script removes the conflict markers itself. Repeated with that regex: both sentences, both rows, no markers, `--check` passes. New wording for the docstring and `AGENTS.md`: "If a generated table conflicts, don't pick a side. Run `uv run scripts/guide.py`, which replaces the conflicted rows, then resolve any markers left in the text."

### 5. `--build` with `--write` publishes a table with fewer builds. Confirmed
`--build gil --write` on a note with three builds replaced six rows with two and said "wrote the table". For a bench.py with `BUILDS`, `--build ft --build gil` also makes free-threaded the baseline, and `--build ft` alone calls every row "baseline".

The opposite happens too. Seven notes were published with fewer builds than their `bench.py` asks for: sharing-objects, start-workers, uvloop and json-encoders (no JIT), search-large-file, sqlite-wal and zstd-dictionaries (default only). Step 5 as written would add columns to them, and nothing records which `--build` was used.

**Fix (in the patch):** before measuring, compare the builds with those in the old table and stop: `the table in the note is for --build gil --build jit --build ft`.

## Medium

### 6. The check for a busy machine doesn't notice a busy machine. Confirmed
| Situation | Checks | Warned |
|---|---|---|
| Others used less than 0.1 cores | 69 | 63 |
| Others used 2.5 cores or more | 33 | 19 |
| A second test, CPU 98 to 100% busy most of the time | 50 | 26 |

Three spinning processes gave 10%, 10% and 13%, so no warning. The loop needs one of four cores, so it often has a free one, and when idle it measures the unevenness of the VM. `--wait-for-calm 10` would therefore often wait for minutes on an idle machine and start at once on a busy one. Its first round in each process isn't slower, so that isn't the cause.

**Fix (in the patch):** `psutil.cpu_percent(2)`. psutil comes with pyperf. With 0, 1 and 3 spinning processes it showed 1.0, 2.0 and 4.0 busy cores, in two rounds (another agent used one). The loop said 28%, 14% and 129%, then 37%, 22% and 138%. The loop's value is still saved as `noise`.

### 7. `put_into_note` can destroy prose or leave two tables. Confirmed, no present note is affected
- Text between the machine line and the table: the new table goes above it and the old one stays below.
- No table yet, and a line starts with "CPython 3.", also under `## Sources`: `CPython 3.14 changed this: [issue](...)` was replaced by the report.
- A remark added by hand to the machine line is lost. That is acceptable, but should be said.

**Fix (in the patch):** search only inside `## Results`, and refuse if the line isn't followed by its table.

### 8. `guide.py` corrupts some cells without an error. Confirmed, no present cell is affected
`--check` and the tests passed in the first two cases:
- `` `a | b` `` gives a row with one column too many.
- `` `handlers[name](x)` `` becomes `` `handlers[name](techniques/collections/membership/x)` ``.
- A link in `when` isn't rewritten. `[this](README.md)` then points to the main README, which exists, so the link test can't see it.
- A line break in a cell splits the row, and the next run no longer recognizes the table.
- A file without `[[rows]]` ends in `KeyError: 'rows'`, though the docstring says "any number". The present notes use `rows = []` above `[index]`, which the docstring doesn't mention.

**Fix (in the patch):** skip code when rewriting links, rewrite `when` too, refuse a bare `|` or a line break, and use `content.get("rows", [])`.

### 9. `--history` can't answer the question of step 7. Confirmed
- **Slower variants lose their digits.** A table said "31.68× slower" and the history `0.03×`, which covers 29× to 40×. So a move there is invisible.
- **Repeats are dropped.** Runs of 1.50, 1.20, 1.50 and 1.00 are shown as `1.50×, 1.20×, baseline`, under a title that lists four runs. Equal times are called "baseline".
- **Means against medians.** They were within 5% in 11 of 16 rows, but one row of `memory-order` was 4.57× slower in the table and 2.94× in the history, and two others differed by 15% and 17%. This was a busy machine with 2 ms timings, so a full run should differ less. Published rows with ±34% show that it can still happen.
- **Machine and Python version aren't shown**, though both are saved. This session's CPU runs at 2.10 GHz, the published tables are from 2.30 GHz.

**Fix (in the patch):** save the mean of each process, so the newest column equals the table, write "1.43× slower" as the table does, give each run its own column, and list date, kind, Python and machine above. The rest of the statistics is right.

### 10. `--skip-done` and `--history` treat different things as the same. Confirmed from the code
The key is the hash of `bench.py` only. Not noticed: changed helper files (`app.py` and `heavy.py` in start-workers, `clients.py` in uvloop, `kernels.py`, `build.py` and the typed files in compile-one-loop, `workload.py` in sampling-profiler), another machine, or a newer 3.15. As `runs/` is committed, a run on a Mac would count as done in the cloud.

**Fix (in the patch):** hash all `.py`, `.pyx` and `.c` files of the folder, and compare machine and Python version. A changed claim script then starts a new history too, which is harmless.

### 11. One broken benchmark still ends the batch. Confirmed
Only `CalledProcessError` and `SystemExit` are caught. An import error in the first `bench.py`, or a note without `## Results`, ended the batch with a traceback, and the second technique never ran. The comment in the code promises the opposite.

**Fix (in the patch):** `except (Exception, SystemExit)`. Ctrl-C still stops everything.

### 12. Steps in `AGENTS.md` that contradict each other. Confirmed by following them
- **Order:** step 4 gives a reviewer "the draft" and step 5 writes into the note, but step 6 creates it. Make step 6 the new step 4, before the review: "Write a draft of the note with the same headings as the existing ones, and delete the results you copied."
- **Step 5 against 7:** step 5 recommends `--skip-done`. Repeating that command in step 7 only prints "done". Write: "Run the benchmark a second time, without `--skip-done` and `--write`, and look at `--history`."
- **Vague:** "If a ratio moves much" needs a number, for example "by more than 10%". "Set a limit for the whole task" needs a default, for example "two hours for a note".
- **Missing:** after `--write`, the ratios in the text and in `guide.toml` have to be updated. Only a message on the terminal says so. Also missing: when something belongs in `records/`, and that `--build` must match the note.
- **Not true:** "Any other script there checks a single claim". `kernels.py`, `build.py`, `app.py`, `heavy.py`, `clients.py` and `workload.py` are parts of benchmarks. `runs/` doesn't exist yet, so it isn't "every run so far". Write "every run since January 2027".
- **Length:** it grew from 807 to 1,370 words, and every session loads it. The list "Before you run a benchmark" is the part to move into its own file, because step 4 gives it to a reviewer anyway.

## Small

### 13. Files in `runs/`. Confirmed
- **They are a new place for conflicts.** Two branches that measure the same note both add a last line, and Git conflicts. If a marker stays, `--history` ends in `JSONDecodeError`. Fix: a `.gitattributes` with `runs/**/*.jsonl merge=union`. Tried: it merges and keeps both lines. I didn't check whether GitHub's merge button respects it.
- **`stdlib-since-3.14` is saved as `stdlib-since-3.jsonl`**, because `with_suffix` cuts off ".14". Fixed in the patch.
- **`--fast` runs are saved too**, and `AGENTS.md` says to commit the file. The patch no longer saves them.

### 14. Other
- The line about noisy timings is left out when there are none, and no older table has it. So the rule "more than a fifth" can't be applied to present tables such as `memory-order`. Always print the count.
- `--write` refuses `--fast`, but takes `--min-time 0.001` and calls it "full run, 1 ms timings". Refuse less than 0.05.
- `AGENTS.md` says that cutting and hashing got "1.05 times" faster. Nothing in the copy measures or mentions that, though the file promises a measurement or a link for every number. Add the case to `memoryview-slices`, or drop the number.
- `records/2026-12-round-two/README.md` calls `documentation-of-compilers.md` "a check of claims about Cython, mypyc, Numba and cffi". The report says "NOT READ" for all four, because the hosts were blocked. Say so.
- The docstrings of `who_works.py` and `page_cache.py` have no command, and the others work only from inside the folder.

## Question 3: do small pull requests still collide?
- Rows far apart merge cleanly, and `--check` passes afterwards.
- Rows next to each other still conflict in `GUIDE.md` and `README.md`. The repair is mechanical once 4 is fixed, but somebody has to do it locally. So "no longer collide" is too strong. "Collide less often, and a script repairs it" is right.
- `BACKLOG.md`, `pyproject.toml` and `uv.lock` can collide as before. I didn't try those.

## Checked and found right
- **Failure in the middle:** a build that fails leaves the note and `runs/` unchanged, and the batch goes on. An interrupted run writes nothing before all builds are done (from the code).
- **`--skip-done` after other options:** a rough run, another `--min-time` or fewer builds don't count as done (from the code). A changed `bench.py` starts a new history.
- **The lock** works: a second call waited, then ran.
- **Statistics:** the spread is the standard deviation of all values divided by the mean, as in the table, and the count of noisy timings uses the same number. Calibration runs are left out.
- **`guide.py`:** a wrong table name gives a clear error and writes nothing. Two rows with the same order are sorted by folder, so the result is always the same. Links like `README.md#results`, external links and `\|` work. The generated tables are identical to the old ones: apart from the markers, `GUIDE.md` didn't change.
- **`records/`:** no mail addresses, tokens, session ids, IP addresses, host names, user names or personal paths. The links work. All 20 tables marked as "the table in the note" match the notes. `runs/` stores the CPU model, core count and system, no host name.
- **Scripts:** `storing.py`, `kernel_time.py`, `who_works.py`, `first_call.py`, `page_cache.py`, `networkx_get.py` and `places_in_memory.py` run and show what their notes say, in direction, not in exact numbers, because the machine was busy. `who_works.py`: 4 of 4 workers for processes and interpreters, `[4, 1, 2, 2, 1]` for threads. `page_cache.py`: 100%, then 0%. `places_in_memory.py` takes 1:44 minutes: shifted starts took 100 copies from 468 to 380 ns and 300 from 672 to 548 ns, huge pages and one block changed little.
- **Numbers in `AGENTS.md`:** "13 times" for pybase64 and "16 times" for slices match the notes.
- **Checks:** pytest on both builds and ty pass. Ruff passes in a clone with Git. In the frozen copy it complains about the ignored `build/` folder, only because the copy isn't a Git repository.
- **Windows:** `fcntl` makes `bench.py` fail on import, but it already needed `/proc/cpuinfo` there, so nothing is lost. macOS has everything the script uses. I couldn't run either.
