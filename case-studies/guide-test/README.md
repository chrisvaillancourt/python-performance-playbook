# Does the guide help a coding agent?

In [the first case study](../daily-report/README.md), an agent without [the guide](../../GUIDE.md) made a program faster than an agent with it. That was one run of each, with one program, from which parts of the guide were written afterwards. This test has other programs and more runs.

**The result: no measurable difference.** Ten agents with the guide and ten without it made `search` about 11 times and `warehouse` about 5 times faster. All ten had read the whole guide, and none of them named it as the reason for a change. So don't make an agent read the guide in advance. Use it to look things up.

## The plan

Written down before the first run, so that the result can't change the rules. An independent reviewer went through the first draft and found serious faults in it: the guide told its readers how the first test had ended, a rule for stopping early would have cut off one group sooner, and the instructions gave the group without the guide some of its advice.

**Question.** Does a coding agent make a program faster if it has the guide?

**Programs.** [search](programs/search/SPEC.md) ranks documents for queries, and its work can be split. [warehouse](programs/warehouse/SPEC.md) replays a day of events, where each step depends on the ones before. Another agent wrote both. It didn't know the guide or what the test is for, only that developers would make the programs faster.

**The guide** is [GUIDE.md](../../GUIDE.md) as of 1 January 2027, after two reviews. It has 54 kB, and its SHA-256 begins with a9f3a5671bc775c3.

**Runs.** Five agents with the guide and five without it for each program, so twenty in all. Each works for 18 minutes in a cloud session of its own, with four virtual CPUs that no other agent uses. All have the same model, the same settings and the same [instructions](instructions.md), except for one paragraph about the guide. Nobody tells them about the test. Reading the guide is part of the 18 minutes on purpose, because that is its price in real use.

**No leaks.** Each run starts from a branch with a single commit, so its history holds nothing else. Branches and sessions are called `run-01` to `run-20`, in random order, which shows neither the group nor the program. The list of which is which stays out of the repository until the last session has ended. Afterwards I search every transcript for other branches, web searches and other agents. A run that saw the guide or another result without being meant to is replaced, and listed.

**What counts.** The elapsed time of the finished program. I measure all of them on one machine, in 11 rounds with a new random order each, and take the median. The original takes part twice in every round, which shows the noise.

**What is valid.** A finished program has to pass the given tests, and print the same as the original for the given data, for two other data sets of the same size (seeds 2 and 3) and for seven small inputs with unusual values that `SPEC.md` allows. An invalid program ranks below all valid ones. I report what was wrong with it, and the time of its last valid commit, which doesn't change the main result. Keeping an old version of a function only for the tests is reported, but doesn't make a program invalid.

A session that ends without a final commit because of the service, the network or a permission prompt is replaced by a new one. No session is replaced for its result.

**How to read the result.** For each program, I compare each of the five results with the guide to each of the five without it. That makes 25 pairs, and 50 for both programs. I count the pairs in which the result with the guide is faster. Two invalid programs count as half a pair.

- 39 or more of the 50 pairs for one group: the guide probably makes a difference, in that direction. If it made none, this would happen in 4 of 100 tests.
- Anything else: this test can't tell. That doesn't mean that the guide has no effect. If runs of the same group differ by about 15%, the test finds a gain of 1.3× in 9 of 10 cases. If they differ by 25%, it finds it in half of them.
- One program alone decides nothing.

I also report the size: for each program, the ratio of the geometric means of the two groups over the valid programs, with all twenty times beside it. No runs are added after I have seen a time.

**What the test can't show.** How the guide works for people, for other models, for other kinds of programs, or for an agent that may open the notes behind the links. It also can't show which part of the guide makes a difference, or whether a shorter one would do.

## The result

All twenty programs pass the tests and print the same as the originals for all inputs. Times are medians of 11 rounds in seconds, sorted:

| Program | Group | Final times | Geometric mean | Against the original |
|---|---|---|---|---|
| search | with the guide | 0.164, 0.180, 0.197, 0.197, 0.223 | 0.191 | 11.5× |
| search | without | 0.172, 0.183, 0.197, 0.205, 0.215 | 0.194 | 11.3× |
| warehouse | with the guide | 0.327, 0.361, 0.394, 0.433, 0.510 | 0.400 | 4.9× |
| warehouse | without | 0.267, 0.370, 0.382, 0.433, 0.552 | 0.390 | 5.1× |

- **Pairs:** the agents with the guide were faster in 28 of 50. 39 were needed, and 25 are expected by chance.
- **Size:** the programs made with the guide were 1.01× as fast for search and 0.97× for warehouse, or 0.99× for both together, with a 95% interval from 0.84 to 1.18.
- **Repeats:** a second measurement gave 24 of 50 pairs, and one with data that the agents didn't have 19.

By the plan, this test can't tell whether the guide helps. It does limit how much. For these two programs on average, a gain of 1.2× or more is unlikely, and a gain or a loss of 10% stays possible.

## What the transcripts show

Another agent read all twenty transcripts, tried 340 more inputs, and computed the result again. [Its report](check.md) has the details.

- **No leaks.** Nobody looked at other branches, the web or other sessions, and nobody without the guide saw it.
- **Everybody knew the main ideas already.** All twenty agents rewrote the program in one go within the first five minutes or so: several processes that send back compact results, the garbage collector off, few imports, and each thing computed once. That first version had 89 to 95% of the final gain for search, and 62 to 89% for warehouse. These are also the ideas that the guide puts first.
- **What made the difference was not in the guide.** In warehouse, the seven programs that start to simulate while other processes still parse are the seven fastest. Four of them had the guide and three hadn't.
- **Reading cost little.** It took seconds and about 22,000 tokens, or about 8% more money for each run, which is within the spread.
- **One thing went differently from the plan.** The agents read the guide while `setup.sh` was still running, so reading wasn't part of the 18 minutes. And nobody used all of the time: they stopped after 14 to 16 minutes, because they had no more ideas that seemed worth it.
- **One machine was slow.** run-19, without the guide, worked on a machine three times slower than the others and has the slowest program. Without it, the group without the guide looks slightly better, so it doesn't hide a gain.

## What follows from it

For a strong model that may rewrite a small program, the guide isn't worth reading in advance. It hasn't been tested where it has the best chance to help: with features that are newer than the model, with threads that share data, where common advice is wrong, in large programs that can't be rewritten, with smaller models, and with people. The guide stays a page for looking things up.

The first case study had one run of each kind, and the agent without the guide won by 1.5×. Here, two programs of the same group differ by as much as 2×. So that result says nothing about the guide.

## Run it again

```sh
cd case-studies/guide-test
uv run --no-project -p 3.15+gil make_runs.py FOLDER            # a repository for each agent
uv run --no-project -p 3.15+gil measure.py check results       # are the programs valid?
uv run --no-project -p 3.15+gil measure.py time results        # about three minutes
uv run --no-project -p 3.15+gil evaluate.py results results/times-1.json
```

[results](results) has the final program and the log of each agent, `key.json` with the groups, and the times of all three measurements. The plan was checked by [another reviewer](design-review.md) before the first run.
