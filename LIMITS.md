# Limits

**Of the tool**
- It trusts your `ok` and `value`. It does not run solvers or check results.
- It only knows the free tools you list. Search again just before you decide.
- `lock` records a fingerprint and a time on your own machine. It shows an accidental change, not a determined cheat. Commit the lock file to a public repository if others should be able to check the time.
- In a `score` study, a task where the challengers are worse than the free tools counts as 0. That is what a buyer sees, but it flatters the solvers. The output gives the number of such tasks.
- The 95 % range covers the choice of tasks, not the luck of the solvers' seeds.
- NO ROOM means "below the bar you set, on these tasks, against these tools". Better solvers may appear; so may better free tools.
- `pay` was tested on a one-node local chain, with one validator. It has not been used on testnet or mainnet.
- Nobody outside this entry has used the tool yet.

**Of our studies**
- They have no lock file; the tool did not exist yet. We wrote the board rules into a private log before the results they judge. This repository cannot prove that. Two changes are stated in the notes of the studies: one condition was left out, and one router was run again with another flag after 5 boards.
- The clean-up script was written after the first board failures. The study with it uses a bar borrowed from another study.
- The quantum bar was set after our first try and asked for 20 new circuits. We never ran them, because the first 26 already failed.
- All three board studies stopped early: 26 of 52, 26 of 52 and 17 of 21 boards.
- The second-seed control and the hybrid router ran on 9 of the 13 boards that Freerouting left open.
- One seed per tool and board; 180 seconds and 3 threads were passed to Freerouting, and every router process was stopped at 210 seconds at the latest. About 5 seconds of search for each circuit; some runs took longer (ours up to 9.3 seconds, quspect-tuned up to 14.4 seconds), and two valid quspect times plus two failed tket times were not recorded. Longer runs might change single results.
- The ground-layer setting was tried at one value only.
- BQSKit and 2QAN, two known free quantum compilers, were not run. They could only shrink our gain further.
- "Clean" means that KiCad's rule check passes. It does not mean that the board works.
