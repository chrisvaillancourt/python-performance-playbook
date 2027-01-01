# Does the guide help a coding agent?

In [the first case study](../daily-report/README.md), an agent without [the guide](../../GUIDE.md) made a program faster than an agent with it. That was one run of each, with one program, from which parts of the guide were written afterwards. This test has other programs and more runs.

## The plan

Written down before the first run, so that the result can't change the rules.

**Question.** Does a coding agent make a program faster if it has the guide?

**Programs.** [search](programs/search/SPEC.md) ranks documents for queries, and its work can be split. [warehouse](programs/warehouse/SPEC.md) replays a day of events, where each step depends on the ones before. Another agent wrote both. It didn't know the guide or what the test is for, only that developers would make the programs faster.

**Runs.** Three agents with the guide and three without it for each program, so twelve in all. Each works in a cloud session of its own, with four virtual CPUs that no other agent uses. All have the same model, the same settings and the same [instructions](instructions.md), except for one paragraph about the guide. Nobody tells them about the test.

**What counts.** How much faster the finished program is than the original. I measure all of them on one machine, taking turns, in 11 rounds, and take the median time of each.

**What is valid.** A finished program has to pass the given tests, and print the same as the original for the given data and for two other data sets that the agents don't have. A program that fails is reported and counts as 1×.

**How to read the result.** For each program, compare the three results of one group with the three of the other:

- If all three of one group are faster than all three of the other, for both programs and in the same direction, the guide very likely makes a difference. By chance, that would happen in one of 200 tests.
- If that holds for one program only, it is a hint and no more.
- Anything else means that this test can't tell. Then the guide has to justify its length in another way.

**What the test can't show.** How the guide works for people, for other models, for other kinds of programs, or for an agent that may open the notes behind the links.
