# Before you run a benchmark

A list for the author of a benchmark and for its reviewer. Every mistake on it was made in this repository, most of them several times.

- **The best alternative is missing.** Before you write that the standard library is good enough, measure the best package. base64 "had caught up" until pybase64 turned out to be 13 times faster. Ask also whether plainer code would do, or a function that looks at the problem from another side.
- **The data flatters a variant.** Real strings from a file aren't the same objects as your constants, and their hashes aren't computed yet. Integers up to 1,024 are handled specially. Texts may start differently, hold other characters than ASCII, or have no match.
- **Only one size, type or order was measured.** Try a small and a large input, few and many items for each key, sorted and shuffled data. Put the result of each into the note, or limit the claim.
- **The variants do different work.** They must return the same value, and do their setup on the same side of the clock.
- **Only a part of the work was measured.** If a program also has to read, convert or write the data, add a case with the whole step. A gain of ten times in one step can be nothing for the whole.
- **The rewrite behaves differently.** Try an empty input, NaN, a missing field, a bool, an error in the middle, and other Python versions. Say what changes.
- **The cause is a guess.** Look it up in the source or test it. Otherwise say that it isn't known.
