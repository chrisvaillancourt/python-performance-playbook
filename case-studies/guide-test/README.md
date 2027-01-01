# Does the guide help a coding agent?

In [the first case study](../daily-report/README.md), an agent without [the guide](../../GUIDE.md) made a program faster than an agent with it. That was one run of each, with one program, from which parts of the guide were written afterwards. This test has other programs and more runs.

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
