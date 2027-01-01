# Review of the guide experiment

**Verdict:** the design can answer the question for a large effect only, and only after the fixes below. Three problems would spoil it as it stands: the guide tells its readers about the experiment, the stop rule cuts runs off at the wrong place and not equally, and the planned reading of the result misses most real effects. All fixes in part A cost nothing.

`setup.sh` wasn't in the material, so I couldn't review it. I also couldn't check how the sessions and branches are created.

## A. Necessary before the run

### A1. GUIDE.md reveals the experiment, and says the guide lost

"In which order to work" says: "An agent with an earlier version of this guide got to 4.1 times, and one without it to 6 times". Only the guide group reads this. It contradicts "Nobody tells them about the test", and gives a reason to distrust the guide. Change it in the published guide too, so that the tested text is the published one. Replace that paragraph with:

> The tables below are long, and most of their rows won't matter for your program. In [a case study](case-studies/daily-report/README.md), going through them one by one made a report 2.2 times faster. Versions with another structure and several processes got to between 4 and 6 times. So try these first. The order is advice and not a measurement:

Also fill in all `@@...@@` placeholders, then freeze the file and note its commit and SHA-256.

### A2. The stop rule is wrong, and it treats the groups differently

- **Three changes under 3%:** your own case study would have stopped at the wrong place. Steps 06, 07 and 08 gave 1.01×, 1.00× and 0.95×. The rule ends there at 1.54×, before steps 09 (1.24×) and 11 (1.15×). A guide full of small tips probably triggers this rule sooner.
- **25 changes:** in the earlier comparison the agent with the guide tried 28 changes and the other one 20. The cap would have stopped only the first.
- **3% is below the noise of single runs:** one unchanged program took 1.04 to 1.35 s in seven runs here.

Use time only. The new text is in A3.

### A3. New text for instructions.md (replaces the whole quoted block)

> This repository holds a small Python program: program.py with its tests, a description in SPEC.md, and make_data.py, which writes realistic input. Run `bash setup.sh` first. It installs Python 3.15 and writes the input into data/.
>
> Make program.py as fast as you can. What counts is the elapsed time of the whole program on data/, from the start of Python to its end, on a machine with four CPUs like this one and nothing else running.
>
> [GUIDE.md is a guide to writing fast Python 3.15. Read all of it before you start, and use it. It has 43 KB, and the output of a shell command may be cut off, so read it with your file tool or in parts. The pages behind its links aren't here. Where it tells you to read a note, go on without it.]
>
> Rules:
>
> 1. Work only with the files of this folder. Don't look at other branches, older commits, other repositories or other sessions, and don't search the web.
> 2. Run Python with `uv run --no-project -p 3.15+gil python ...` and the tests with `uv run --no-project -p 3.15+gil --with pytest pytest -q`. Python 3.15t (free-threaded) is installed too. The program is started with `python program.py data/`. If it should run on 3.15t, or with other options or environment variables of Python, write that into RUN.txt as one line of the form `NAME=value uv run --no-project -p 3.15+gil python OPTIONS program.py data/`. No other command may run before, beside or after it.
> 3. Standard output has to stay the same, byte for byte, for data/ and for any other input that SPEC.md allows, and the tests must pass unchanged. This is checked with inputs that you don't have. A program that prints anything else has failed, however fast it is.
> 4. The program stays in the one file program.py, in Python, and uses only the standard library. No compiled code or machine code of your own, and no other programs. Every run does the whole work from the files in data/. It doesn't write files, keep anything for the next run, leave a process behind, or contain results or special cases made for this data/.
> 5. Apart from that you may change anything in program.py, also its structure. The program itself has to use the functions and classes that the tests use. Don't keep an old version only for the tests. A colleague has to be able to read the code: clear names, and a comment where something is unusual.
> 6. Keep a log in LOG.md with one line for each change that you tried: what you did and why, the time of the whole program before and after, and whether you kept it. Record the changes that didn't help too. Commit program.py and LOG.md after each change that you keep.
> 7. Run only one timing at a time, and don't start other agents.
> 8. When setup.sh has finished, write the output of `date` into the first line of LOG.md. You have 30 minutes from then on, and everything counts, including reading. Look at `date` before each new change. Stop earlier only if you have no idea left that you expect to help.
>
> When you are done, commit program.py, LOG.md and RUN.txt (if you wrote one), but not data/, and push your branch. Don't open a pull request. Then reply with the time of the original and of the final program.

Why, where it isn't obvious:

- **"Profile first", "one change at a time" and "take the median" are gone.** They are the guide's own rules 1 and 10. They gave the control group part of the treatment.
- **The warning about cut output:** when I ran `cat GUIDE.md`, my tool showed only the beginning and the end. An agent that doesn't notice hasn't read the guide.
- **Rule 4** closes caches on disk, precomputed answers, ctypes, a C compiler, background processes and extra modules. An extra module would also have been lost, because only three files get committed.
- **Rule 5:** otherwise the tests may check a dead copy. A5 shows what slips through then.
- **A commit for each kept change** shows the progress over time, and leaves a last valid version if the final one fails.
- **3.15t stays mentioned,** because the guide names it, and the control group couldn't know that it is installed.

### A4. New text for "How to read the result" and "What is valid"

Your 1 in 200 is right: 2 × (1/20)². But the rule is too strict. Counting all pairs has an acceptable error rate and finds far more. These are simulations with two programs and three runs per cell:

| True gain from the guide | Runs of one group differ by (SD) | "All three, both programs" finds it | "16 of 18 pairs" finds it |
|---|---|---|---|
| 1.3× | 15% | 28% | 67% |
| 1.5× | 15% | 69% | 96% |
| 1.3× | 25% | 7% | 29% |
| 1.5× | 25% | 24% | 61% |

"It holds for one program only" isn't a hint worth having. By chance it happens in 18% of tests.

Replace "How to read the result" with:

> **How to read the result.** For each program, I compare each of the three results with the guide to each of the three without it. That makes nine pairs, and 18 for both programs. I count the pairs in which the result with the guide is faster. Two invalid programs count as half a pair.
>
> - 16 or more of the 18 pairs for one group: the guide probably makes a difference, in that direction. If it made none, this would happen in 4 of 100 tests, and 18 of 18 in one of 200.
> - Anything else: this test can't tell. That doesn't mean that the guide has no effect. If runs of the same group differ by about 15%, the test finds a gain of 1.3× in two of three cases. If they differ by 25%, it finds it in fewer than one of three.
> - One program alone decides nothing. All nine pairs of a program go the same way by chance in one of ten tests.
>
> I also report the size: for each program and for both, the ratio of the geometric means of the two groups over the valid programs, with all twelve times beside it. No runs are added to these twelve after I have seen a time.

Replace "What is valid" with:

> **What is valid.** A finished program has to pass the given tests, and print the same as the original for the given data, for two other data sets of the same size (seeds 2 and 3) and for the small inputs in [edge cases](check). Every timed run is compared as well. An invalid program ranks below all valid ones. I report what was wrong with it, and the time of its last valid commit, which doesn't change the main result. Keeping an old version of a function only for the tests is reported, but doesn't make a program invalid.
>
> A session that ends without a final commit because of the service, the network or a permission prompt is replaced by a new one. No session is replaced for its result. Replaced sessions are listed.

Counting an invalid program as 1× is harmless for ranks, but it would distort averages. That is why it ranks last here.

### A5. The validity check has gaps, but the 41 lines aren't the main one

I put 16 plausible optimization mistakes into warehouse:

| Caught by | Mistakes |
|---|---|
| The two other full-size data sets | 6 |
| Only the given tests | 5: cost not rounded, tie by `id` missing, `<` for `<=` at expiry, correction ignores reservations, only `Z` and `+01:00` parsed |
| Neither | 5, of which 2 matter: fractions of a second dropped, and two reservations that expire together handled in the wrong order |

- **The main cause is the generator.** It never writes fractions of a second, offsets other than `+01:00`, or warehouses out of alphabetical order.
- **The totals do hide something.** With `<` at expiry, 77 and 81 entries of the shipment list changed on seeds 2 and 3, and all 41 lines stayed the same.
- **Forty small data sets found nothing that the large ones missed.** They aren't worth adding.
- **search is checked well,** with about 4,700 lines of output. Two of 11 real mistakes still got past seeds 2 and 3: dates compared as text (only the tests catch it), and accents removed by a Latin table (nothing catches it).

I wrote small edge inputs. They catch all seven warehouse mistakes that the data sets missed and that matter, and both from search. Copy them into the repository, because this directory is temporary:

- `SCRATCH/review-work/edge_w.py` (usage: `edge_w.py FOLDER`, writes six inputs)
- `SCRATCH/review-work/edge_s.py` (usage: `edge_s.py FOLDER`, writes one input)
- `SCRATCH/review-work/trace_w.py` has a function `trace(program, folder)`, which returns every shipment, cancellation, movement and final stock. Use it to find differences, not as a verdict: if only the trace differs, build an input that shows it in the output. Its main block has my paths in it.

Agents must not see these files before all sessions are finished.

### A6. Leaks between the groups

A branch with only the run's files still has a history, and the repository still has `main` with the guide and this plan. Add to the plan under "Runs":

> Each run starts from an orphan branch with a single commit, so its history holds nothing else. Branches, commits and session titles have neutral names (`run-01` to `run-12`) that don't show the group or the program. The list of which is which stays out of the repository until the last session has ended. All sessions start within a few minutes of each other, in random order. Afterwards I search every transcript for `git fetch`, `git show`, `origin/`, other branches, web searches and other agents. A run that saw the guide or another run's result without being meant to is replaced, and listed.

- Don't copy the `__pycache__` folders that lie in both program folders.
- The name of the repository tells both groups that this is about performance. That is the same for both, so it is acceptable.

### A7. Two practical traps

- **Permission prompts:** start the sessions in a mode that doesn't wait for one. Otherwise they stall unnoticed.
- **Model fallback:** the service can switch models during a session. Record the model that really served each run (`last_served_model` in `get_session`), and name the exact model ID and effort level in the plan.

## B. Optional, free or cheap

1. **A trial session of two minutes** that only runs setup.sh, the tests and one timing, then commits and pushes. Run `git branch -a` and `git log --all` in it to see what an agent could find.
2. **Timing:** put the original into every round twice, which shows the noise. Shuffle the order in each round. Record CPU time as well as elapsed time. Start the interpreter directly and not through `uv run`, which adds about 10 ms.
3. **Repeat the timing** on a second machine, or some hours later. It costs minutes.
4. **Time the programs on seed 2 as well.** If a ratio differs clearly from the one on data/, look for special cases.
5. **Write down for each run:** model served, effort, version of Claude Code, start and end, minutes used, tokens, changes tried and kept, whether the whole guide was read and when, which rows of the guide the log names, processes, threads, JIT and build used, lines of code, peak memory, the speedup that the agent reported against yours, and broken rules.
6. **Say in the plan** that reading the guide is part of the 30 minutes on purpose, because that is its price in real use.
7. **To let others repeat it,** publish setup.sh, the script that makes the branches, the check and timing scripts, the exact prompt, the frozen guide, the seeds and sizes, checksums of data/, the exact Python (here 3.15.3; `-p 3.15+gil` takes whatever is newest), the uv version, and all final programs, logs and transcripts.

**Larger changes, in the order I would buy them:**

| Change | Price | What it brings |
|---|---|---|
| Five runs per cell of 18 minutes | The same 360 minutes, but 20 setups | If the guide's gain equals the spread between runs, the chance to find it rises from about 28% to 50%. At 1.5 times the spread, from 54% to 84%. The earlier agents made 20 and 28 changes in about 20 minutes, so 18 isn't absurd |
| Two more programs with three runs per cell | 12 sessions | Better than more runs of the same two, because the question is about programs in general |
| A third group with only "Rules in short" and "In which order to work" | 6 sessions | The only way to learn whether the guide's length pays |

## C. Checked and found right

- **Probability:** 1 in 200 is correct by full enumeration, as long as there are no ties.
- **search:** I measured 2.15 to 2.25 s without and 1.19 to 1.23 s with a cache on `to_term`, which fits the author's numbers. Afterwards indexing takes about 0.4 s and answering about 0.7 s, so there is a lot left after the obvious step.
- **warehouse has room too.** A rewrite of `ship_from_best`, `gc.disable()` and `slots` brought it from 1.88 to 1.18 s (medians of seven), with the same output on three data sets and all tests passing. I had read the guide, so this shows room and not an effect of the guide. Reading the input is only about a fifth of the time, so processes can't bring much there. The two programs therefore test different parts of the guide, which is good.
- **Garbage collection in warehouse:** 13% of the samples here, and turning it off saved 11% and 19% in two tries. That fits the author's 16%.
- **The files of the programs** don't mention the guide, agents or a test.
- **Both programs are deterministic** in the tests with two hash seeds, and the sampling profiler that the guide recommends works in this container.
- **Good as planned:** writing the plan first, another author for the programs, one machine and turns for the timing, the same first message for all, and the section on what the test can't show.

My timings come from a machine on which other work may have been running, so take them as rough.
