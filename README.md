# Freefloor

**Before you build a Bittensor subnet: is there room for miners above the best free tools?**

If a free program already does the job, miners will resell it and the subnet pays for copies. Freefloor compares your best solver with *every* free tool on the same tasks, judges the result by a rule you wrote down first, and shows which forgotten tool would have changed your mind.

We first did this check by hand, with scripts, on our own subnet ideas for the 2026 Bittensor Global Hackathon (submitted under Track 2: Developer Tools & Infrastructure). The answer was to stop. Freefloor is that check as a tool. Our studies are in this repository, judged again by the tool, and they are the demo.

![Without one free setting, 12 boards look open instead of 4](docs/cap.png)

[Watch the 81-second video](https://github.com/shiran-yu/freefloor/blob/main/docs/freefloor.mp4) (synthetic voice, with captions).

## Try it

Python 3.11 or newer. No other packages, no wallet, no TAO, no network (you can also run `PYTHONPATH=src python3 -m freefloor ...` without installing).

```bash
git clone https://github.com/shiran-yu/freefloor && cd freefloor
pip install .
freefloor check studies/boards-ground-cap
```

```
Circuit-board routing with a cap on ground-layer track
  VERDICT  NO ROOM   (17 of 21 planned tasks)
  FAIL  tasks left open by every free tool: 4  (needs 10)
  FAIL  share of tasks left open: 23.5%  (needs 33.3%)
  bound    at most 8 tasks can end up open
  without  freerouting: 4 -> NO ROOM
  without  kicad-routing-tools: 4 -> NO ROOM
  without  freerouting-told: 12 -> ROOM   <- would flip the verdict
  without  kicad-routing-tools-told: 5 -> NO ROOM
  skipped  1 partly run: cnlohr_wiflier (a required solver has no line)
  rule     fixed before any result of the 'told' routers (...); no lock file
```

`freerouting-told` is the same free router with one setting changed. Had we forgotten it, 12 boards out of 17 would look open and the rule would say ROOM.

`freefloor report studies/boards-ground-cap studies/quantum-first-try studies/quantum-fair studies/boards-as-routed studies/boards-with-clean-up -o report.html` writes the same as a web page (open `docs/index.html` locally in a browser).

## What we found

| Our idea | Looked like | With every free tool we ran | Verdict |
|---|---|---|---|
| Miners finish circuit boards, with a cap on ground-layer track | 12 of 17 boards open without one router setting | 4 of 17 open, 8 of 21 at most; 10 needed | NO ROOM |
| Miners shrink quantum circuits | our two solvers save 12.7 % of the gates on top of the free compilers we first listed. One check failed even then: 46 % of the circuits saved 10 %, 50 % needed | 2.5 % once the free compiler quspect is counted; 10 % needed | NO ROOM |
| Miners finish boards Freerouting cannot | 13 of 26 boards open | KiCadRoutingTools finishes 0 of those 13, a hybrid of both 0 of the 9 we tried; one third needed. A short clean-up script leaves 2 of 26 open | NO ROOM SO FAR (26 of 52 boards run) |

"On top of" means that a circuit where our solvers were worse counts as 0, because a buyer keeps the free result. Without that rule the 12.7 % would be 9.9 %, and with quspect our solvers would use 6.2 % *more* gates. They were better on 19 of 26 circuits before quspect and on 8 after.

In the first two cases a well set-up free program took most of the gain. In the third, our challengers had nothing to add. We do not claim this holds for other commodities; that is what the tool is for.

## Use it on your idea

```bash
freefloor init my-idea      # writes my-idea/study.toml; add --kind finish to count open tasks
#   list every free tool, your own solvers, how many tasks you will run, and the bar
freefloor lock my-idea      # fingerprint the rule before you have results
#   append one line per task and solver to my-idea/results.jsonl
freefloor check my-idea     # exit code 0 room, 1 no room, 3 not decided yet, 2 error
```

`results.jsonl` holds one line per task and solver:

```json
{"task": "circuit-7", "solver": "free-tool-a", "ok": true, "value": 181}
{"task": "circuit-7", "solver": "free-tool-b", "ok": false}
{"task": "circuit-7", "solver": "my-miner", "ok": true, "value": 176}
```

A failed run needs no `value`; it still needs its line. A task counts once every required solver has one. Your own checker decides `ok`; Freefloor never runs solvers.

- **Two kinds of study.** `score`: how far do challengers get below the best free value? A task where they are worse counts as 0; the output says how many there were. `finish`: how many tasks can no free tool finish, and do challengers finish them?
- **It says when you can stop.** ROOM or NO ROOM before the end means the tasks still to run cannot change it. Otherwise it says SO FAR.
- **`optional` solvers** may lack a line on some tasks. While one does, the verdict stays SO FAR until all planned tasks are run.
- **One lucky task is not room.** The mean must also hold without the best task.
- **Partly run tasks never count**, and the output names them.
- **Unknown names are refused**, so a typing error cannot change the rule in silence.
- **A rule changed after `lock` voids the verdict**: a warning and exit code 2. Found one more free tool afterwards? Copy the study to a new folder, delete `rule.lock.json` there, add the tool, and lock again. The new lock states how many results were already on file.
- **Controls** show whether a gain is only more compute or another seed.

## The same floor as a validator's pay rule

If there is room, pay only for it. `freefloor pay round.json` gives each task's share to the best valid entry that beats the free floor, and sends the rest to the owner UID.

```bash
freefloor pay examples/round.json   # {"uids": [7, 9, 0], "weights": [20479, 10922, 34134], ...}
```

```json
{"owner_uid": 0, "better": "lower", "min_gain": 0.03, "tasks": [
  {"task": "board-2", "size": 64, "floor": 410.0, "entries": [{"uid": 9, "ok": true, "value": 371.0}]}]}
```

`better` is "lower" and `min_gain` is 0 if you leave them out. Each task has a `size` (its share of the reward), a `floor` (the best free value, or `null` if no free tool finishes it) and `entries` with `uid`, `ok` and `value`. List entries in the order they were sealed: a tie goes to the first, so a copy earns nothing.

The lists go straight into `SetWeights` of the Bittensor SDK. [`examples/localnet.py`](examples/localnet.py) does that on a local chain with SDK 11.3.17: it creates a subnet, registers three miners, sends the weights and reads them back. [Our run](docs/localnet.txt) ends with the same shares on chain; the file says how to start the chain. We have not used it on testnet or mainnet. Whether the owner's share is burned depends on your subnet's settings.

## Limits

Read [LIMITS.md](LIMITS.md). Most important: the verdict is only as good as your list of free tools. Freefloor cannot find the tool you did not list; quspect fooled us exactly that way.

## How it is built

- `src/freefloor/core.py`: loading, verdicts, payout. `cli.py`: commands. `page.py`: the report.
- `tests/`: 29 tests, `python -m unittest discover -s tests`. They include 800 random studies in which an early verdict must equal the verdict of the full run.
- `studies/`: rules and raw outcomes. `how/`: the scripts that produced them, as we ran them, with our paths replaced by `WORKDIR`. `how/make_studies.py` turned the raw rows into the files in `studies/`. They need KiCad, the routers and the compilers; they are evidence, not part of the package.

## Prior work, licences, AI assistance

- Everything here was written during the hackathon (from 23 December 2026). It began as a Track 1 subnet idea; we dropped that idea because of these results.
- MIT licence. The boards come from [PCBench](https://github.com/PCBench/PCBench), which is MIT-licensed. Its boards were collected from other people's projects, so we publish only board names and outcomes, never board files. Some circuits come from [QASMBench](https://github.com/pnnl/QASMBench); we publish names and gate counts.
- Tools measured, not included: [Freerouting](https://github.com/freerouting/freerouting) 2.6.0, [KiCadRoutingTools](https://github.com/drandyhaas/KiCadRoutingTools) 0.24.19, KiCad 9.0.9, Qiskit 2.6.3, tket 2.18.6, PyZX 0.10.9, quspect 0.6.4.
- One person entered. The code, the studies and the text were made largely by an AI coding agent (Claude Code) working on that person's instructions. The video uses a synthetic voice.
