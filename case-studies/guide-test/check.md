# Check of the guide test

**Verdict.** The result can be trusted. I found no leak and no invalid program, and my own timing gives the same picture. "No measurable difference" is justified. For these two programs on average, a gain from the guide above about 1.15× to 1.2× is unlikely. A gain of 10% or a loss of up to about 15% stays possible.

**What I read.** All 20 transcripts, which are complete:
- **In full:** every message of the agents, every log, and the code of the programs where a finding depends on it.
- **By search only:** commands and tool outputs, by pattern.
- **Not available:** the agents' reasoning, apart from short status lines. So why an agent did something is known only where it wrote it down.

## Findings

### 1. No leaks. Three programs break the letter of one rule, without effect on the result

- **Nothing forbidden was opened.** The agents used a shell, and nine of them the file tool, only for GUIDE.md. There were no web requests, no other branches and no other agents. The history that each could see had one commit. One agent ran `git fetch`, on its own branch.
- **No agent without the guide saw it.** The guide was in exactly the ten folders where it belonged, in the version that the plan names. After the first message nobody wrote to any session. 19 of 20 sent a closing message to the session that had started them.
- **All 20 programs are valid.** I repeated the official check in a copy: the tests pass and no output is wrong. I also wrote 340 random inputs of my own, 40 of them large. They have fractions of a second, other time offsets, events that come very late, broken lines, unusual Unicode and repeated ids. No program differed from the original on any of them.
- **Rule 4 was kept.** I traced every program: no files written, no other programs, no compiled code. All ran in 4 to 6 processes made with `fork`.
- **Constants are tuned to the generator, but are not special cases.** Seven warehouse programs start simulating early and bet that no event comes much later than its neighbors (20 to 30 minutes in those I checked). If one does, they start again. The output stays right, but such a file is slower. run-14 tuned a limit in the same way, with a fallback.
- **Rule 5, "don't keep a version only for the tests":**

| Run | Guide | What only the tests use |
|---|---|---|
| run-06 | with | `distance_km`. The program has the formula a second time |
| run-13 | with | `build_index` and `search`, thin wrappers around shared code |
| run-17 | without | `search`, a thin wrapper |

In run-01, run-03, run-06 and run-20, `read_events` runs only in the fallback. Two agents (run-12 and run-15) noticed such a case themselves and fixed it. By the plan this is reported and doesn't make a program invalid.

### 2. All ten read the whole guide, at almost no cost in time, and hardly mention it

- **Complete:** every line of GUIDE.md is in the output that each of the ten agents got.
- **When:** in the first seconds, while `setup.sh` was still running. In all ten runs the text had arrived when the 18 minutes began. So the plan's sentence that reading is part of the 18 minutes isn't what happened. It hardly matters, because reading took at most 8 seconds.
- **No later start:** the first commit came after 4.9 minutes with the guide and 5.3 without.
- **Tokens:** about 22,000, which then stay in the context of every later request. The estimated cost was $3.58 a run against $3.31, which is within the spread.
- **Named as a reason:** never. No log and no message names a row or section. The only trace is a comment in a test script of run-01, "the guide's warnings: no orders at all, no events, unreadable input". That refers to the advice to test with empty and wrong input.
- **Possible traces in behavior.** I compared about 30 features, so a few such differences are expected by chance:

| | With | Without |
|---|---|---|
| Used the sampling profiler that the guide recommends | 7 of 10 | 3 of 10 |
| Named tuples in the final program | 7 of 10 | 2 of 10 |
| JIT switched off in RUN.txt | 3 of 10 | 0 of 10 |
| JIT switched on in RUN.txt | 0 of 10 | 2 of 10, for 1 to 6 ms |
| Times as plain numbers instead of `datetime` (warehouse) | 2 of 5 | 4 of 5 |

- **Dropped changes can't be blamed on the guide.** Both groups tried and dropped the same things: the JIT, other allocators, huge pages, a fifth process.
- **One possible case of being misled.** In run-20 the sampling profiler showed 19.5% garbage collection although it was off, and blamed a line that only calls a function. The agent followed both for several minutes and concluded that the sampler had misattributed the time. run-04, without the guide, was misled by the same kind of line. The guide doesn't warn of this.

### 3. What made the programs fast

**Everybody found the main ideas, in the first rewrite, written in one go.**
- **Both programs:** four or more forked processes, results sent with `marshal`, no slow imports, garbage collection off, exit without cleanup.
- **search:** each distinct piece of text becomes a term once, and only the best five are ranked.
- **warehouse:** the nearest warehouse is tried first with an early stop, and waiting orders are indexed by product.

**How much the first version brought.** I timed all 128 committed versions on one machine. The first one already had 89 to 95% of the final gain for search and 62 to 89% for warehouse, on a log scale.

**What separates the warehouse programs: overlap.**
- Seven programs simulate while other processes still parse, and they are the seven fastest. Their mean is 0.37 s against 0.51 s for the other three, or 1.38×. I saw this pattern afterwards, so it is an observation and not a test.
- In the logs the step itself brought 1.67×, 1.37×, 1.32×, 1.30×, 1.23× and 1.05× (run-06, 02, 03, 01, 20, 04).
- Four of five agents with the guide found it and three of five without, so neither group found it clearly more often.
- The fastest, run-16, was the only one with overlap in its first version. It then kept 16 further changes, most of them 1 to 4%: times as floats, distances as packed bytes, shared strings.
- The slowest, run-19, worked on a machine about three times slower than most others. It managed only 18 requests and 8 changes, and has no overlap.

**What separates the search programs: little.**
- The real spread is about 8%, and the noise of one measurement about 5%, so the order in the middle means nothing.
- The three fastest each have an idea the others lack. run-15 adds approximate scores of all documents in large integers. run-08 and run-18 simplify the text with `bytes.translate` before they split it.
- The slowest, run-12, uses the most CPU time. I don't know why.

### 4. Conditions were equal, except for the speed of the machines

- **Same for all:** model, program version, permission mode and tools. All sessions were created within 31 seconds. None was replaced.
- **Nobody used the 18 minutes.** All stopped after 14.1 to 16.1 minutes, most of them writing that the remaining ideas were within noise. For warehouse that was often wrong: the fastest program is 1.2 to 2 times faster than the others.
- **The machines differed.** The original took 1.4 to 2.8 s on 19 of them and 4.8 to 5.9 s on that of run-19. Several agents also saw their machine slow down during the run.

### 5. The evaluation is right, and the conclusion can be a little stronger

- **The arithmetic is correct.** My own script gives the same pairs and ratios. The chance of 39 or more of 50 pairs is 4.4%, as the plan says.
- **The 1.3× sentence is justified.** With the spreads that were seen (9% for search, 21% for warehouse), the pair test finds 1.3× in 95% of cases, 1.2× in 76% and 1.1× in 30%.

Ratios are the time without the guide divided by the time with it. Above 1, the guide group is faster.

| Measurement | search | warehouse | Both | Pairs |
|---|---|---|---|---|
| First, given data | 1.01 (0.87–1.18) | 0.97 (0.70–1.35) | 0.99 (0.84–1.18) | 28 of 50 |
| Second, given data | 0.98 (0.85–1.13) | 0.98 (0.73–1.32) | 0.98 (0.84–1.15) | 24 |
| Other data | 0.95 (0.82–1.10) | 0.94 (0.68–1.29) | 0.94 (0.80–1.11) | 19 |
| Mine, given data | 1.00 (0.87–1.15) | 0.97 (0.73–1.29) | 0.99 (0.85–1.15) | 24 |
| Mean of the four | 0.99 (0.87–1.12) | 0.97 (0.71–1.31) | 0.98 (0.83–1.14) | 25 |

- **Method:** 95% t intervals on the logarithms of the times, with each run as one observation. "Both" is the mean of the two log ratios, with Satterthwaite's degrees of freedom. An exact rank-based interval agrees: 0.87–1.20 and 0.68–1.40 for the first measurement.
- **The four rows are not four experiments.** They time the same 20 programs, so they reduce only the noise of the timing.
- **What the first measurement rules out on average:** 1.3× (one-sided p = 0.003) and 1.2× (p = 0.016). It doesn't rule out 1.1× (p = 0.11).
- **warehouse alone** doesn't exclude 1.3× in either direction.
- **Without run-19,** the slow machine in the group without the guide, warehouse is 0.89 (0.68–1.16) and both 0.94 (0.81–1.08). So that machine didn't hide a gain from the guide.
- **Name one measurement as the main one.** The plan foresaw one, and there are three. Use the first and call the others repeats. The verdict is the same with each.

### 6. What this says about the guide

**It allows these conclusions:**
- This model, free to rewrite a 300-line program for about 15 minutes, gained nothing from the guide that this test could see.
- The guide didn't slow the start and cost about 22,000 tokens.
- Its most important advice (drop work, change the shape of the data, split over processes) was what every agent did without it.

**It doesn't show** that the guide is wrong or useless for people, for weaker models, for larger programs, or where the whole program can't be rewritten. It also can't show which part helps. Two programs say little about programs in general.

**Was there a ceiling?**
- **search: probably.** Ten agents ended close together, and the first five minutes brought nearly everything.
- **warehouse: no.** The fastest program is twice as fast as the slowest. There was room, but what was missing is only hinted at in the guide.

**What the guide could take from these runs.** These are leads, measured by the agents in single programs:
- Let the serial part start while other processes still parse. Keep one CPU free for it: a fourth parser made five of five programs slower.
- Don't call `marshal.load` on a pipe. It reads object by object and turned a gain into a loss in run-01 and run-02. Send the length first, then use `marshal.loads`.
- Use numbers instead of `datetime` and `timedelta` in a hot simulation. Floats beat large integers by about 4% in two programs.
- The sampling profiler can blame a line that only makes a call, and can show garbage collection that is switched off.
- Two pieces of advice held up. All 20 agents tried the JIT and only two kept it, for 1 to 6 ms. The six runs that timed the free-threaded build found it 4 to 22% slower than processes.

**A better test:**
1. **Tasks where the model's knowledge fails:** features that are new in 3.15, free threading with shared data, or common advice that is wrong. Count wrong turns as well as time.
2. **Programs that can't be rewritten in one go:** larger code, a fixed interface, or a memory limit.
3. **More programs instead of more runs,** such as eight programs with three runs in each group.
4. **A third group** with only "Rules in short" and "In which order to work", and a run with a smaller model.
5. **Time every commit,** so that a head start shows even if all end at the same place.
6. **Check the speed of each machine first,** and replace slow ones before the agent starts.
7. **Start the clock before the guide is read.**
8. **Plan the size.** With these two programs and spreads, finding 1.15× in 80% of cases needs about 10 runs in each group and program, and 1.1× about 22.

## Tables

Final time is the geometric mean of the four measurements. Tokens read are almost all from the cache. Changes are my count of the log entries, where an entry with several options counts once. Times are UTC on 1 January 2027, and minutes run from the first line of the log to the last event.

| Run | Program | Guide | Start | End | Minutes | First commit, min | Requests | Tokens written | Tokens read | Cost, $ | Tried / kept | Final, s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| run-10 | search | with | 06:22:30 | 06:36:36 | 14.1 | 4.7 | 26 | 72k | 4.3M | 3.40 | 12 / 6 | 0.210 |
| run-12 | search | with | 06:22:36 | 06:37:47 | 15.2 | 3.4 | 33 | 79k | 5.7M | 3.97 | 14 / 9 | 0.241 |
| run-13 | search | with | 06:22:40 | 06:36:45 | 14.1 | 6.4 | 24 | 67k | 3.8M | 3.18 | 17 / 9 | 0.204 |
| run-15 | search | with | 06:22:41 | 06:37:57 | 15.3 | 5.0 | 24 | 81k | 4.1M | 3.60 | 12 / 8 | 0.179 |
| run-18 | search | with | 06:22:47 | 06:38:04 | 15.3 | 5.7 | 28 | 69k | 4.7M | 3.45 | 12 / 5 | 0.196 |
| run-05 | search | without | 06:22:24 | 06:37:53 | 15.5 | 6.8 | 24 | 69k | 3.6M | 3.07 | 13 / 8 | 0.214 |
| run-08 | search | without | 06:22:32 | 06:38:11 | 15.7 | 4.2 | 29 | 84k | 4.6M | 3.69 | 17 / 12 | 0.186 |
| run-09 | search | without | 06:22:32 | 06:37:45 | 15.2 | 7.2 | 27 | 64k | 3.9M | 2.95 | 17 / 11 | 0.201 |
| run-14 | search | without | 06:22:38 | 06:38:19 | 15.7 | 5.6 | 30 | 85k | 4.6M | 3.93 | 16 / 11 | 0.198 |
| run-17 | search | without | 06:22:46 | 06:37:42 | 14.9 | 4.4 | 27 | 76k | 4.0M | 3.25 | 11 / 4 | 0.214 |
| run-01 | warehouse | with | 06:22:22 | 06:37:12 | 14.8 | 4.4 | 30 | 73k | 5.1M | 3.67 | 13 / 9 | 0.433 |
| run-03 | warehouse | with | 06:22:23 | 06:37:42 | 15.3 | 4.4 | 31 | 73k | 5.3M | 3.68 | 16 / 9 | 0.420 |
| run-06 | warehouse | with | 06:22:28 | 06:37:00 | 14.5 | 5.0 | 27 | 73k | 4.5M | 3.51 | 12 / 7 | 0.350 |
| run-11 | warehouse | with | 06:22:35 | 06:38:42 | 16.1 | 4.5 | 24 | 76k | 4.1M | 3.51 | 12 / 7 | 0.517 |
| run-20 | warehouse | with | 06:22:52 | 06:37:38 | 14.8 | 5.2 | 29 | 78k | 5.1M | 3.79 | 11 / 6 | 0.367 |
| run-02 | warehouse | without | 06:22:18 | 06:37:51 | 15.6 | 4.7 | 36 | 76k | 5.8M | 3.77 | 21 / 13 | 0.366 |
| run-04 | warehouse | without | 06:22:23 | 06:37:08 | 14.8 | 5.1 | 24 | 69k | 3.6M | 3.05 | 12 / 6 | 0.379 |
| run-07 | warehouse | without | 06:22:28 | 06:38:27 | 16.0 | 4.7 | 32 | 71k | 4.8M | 3.37 | 13 / 7 | 0.454 |
| run-16 | warehouse | without | 06:22:41 | 06:38:19 | 15.6 | 5.2 | 32 | 82k | 5.0M | 3.68 | 24 / 17 | 0.287 |
| run-19 | warehouse | without | 06:22:53 | 06:37:57 | 15.1 | 5.1 | 18 | 55k | 2.4M | 2.38 | 8 / 5 | 0.561 |
| Mean | | with | | | 14.9 | 4.9 | 27.6 | 74k | 4.7M | 3.58 | 13.1 / 7.5 | |
| Mean | | without | | | 15.4 | 5.3 | 27.9 | 73k | 4.2M | 3.31 | 15.2 / 9.4 | |

**The first committed version against the final one** (geometric means, all versions timed in turns, 7 rounds):

| | With, first | Without, first | With, final | Without, final |
|---|---|---|---|---|
| search | 230 ms | 221 ms | 196 ms | 185 ms |
| warehouse | 606 ms | 539 ms | 395 ms | 394 ms |

**Limits of my check.** I timed on the same machine as you. It is shared and noisy: in your measurements the median of the original was up to 27% above its fastest run. Files appeared in the repository while I worked, so other work may have run during my timings.
