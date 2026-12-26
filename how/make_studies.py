"""Convert our raw bench rows into the public Freefloor studies (publish/freefloor/studies). No board files are copied, only names and outcomes."""
import collections, json, pathlib
OUT = pathlib.Path('publish/freefloor/studies')
def dump(name, rows, toml):
    d = OUT / name; d.mkdir(parents=True, exist_ok=True)
    (d / 'results.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in sorted(rows, key=lambda r: (r['task'], r['solver']))))
    (d / 'study.toml').write_text(toml.strip() + '\n'); print(name, len(rows))
B = collections.defaultdict(dict)
for r in map(json.loads, open('runs/pcbraw/results.jsonl')): B[r['board']][r['solver']] = r
def info(n): return json.load(open(f'data/pcbraw/open/{n}.info.json'))
def why(r):
    if r.get('unconnected') is None: return r.get('why') or 'no output'
    return ', '.join([f"{r['unconnected']} unconnected"] * bool(r['unconnected']) + [f'{v} {k}' for k, v in (r.get('errors') or {}).items()]) or 'clean'
def row(n, name, r, ok, **k): return dict(task=n, solver=name, ok=bool(ok), pads=B[n]['human'].get('pads'), result=why(r), seconds=r.get('sec'), **k)
def best(v, s, f): return next((x for x in (v[s], v.get(s + 'fix')) if x and f(x)), None)
H = {n: v for n, v in B.items() if v['human']['clean']}
# 1. as routed
N = dict(fr='freerouting', krt='kicad-routing-tools', fr2='freerouting-seed2', mix='freerouting-then-krt')
dump('boards-as-routed', [row(n, N[s], v[s], v[s]['clean']) for n, v in H.items() for s in N if s in v], f'''
title = "Circuit-board routing, routers as they come"
question = "Of the boards that Freerouting cannot finish, how many can another open router finish?"
kind = "finish"
planned = {len(H)}
notes = [
  "Task: an original open-hardware board (PCBench) with its tracks removed; ok means KiCad 9.0.9 reports no error and no open connection.",
  "Freerouting capped at 180 s and 3 threads; all router processes stopped at 210 s at the latest. The human layout of every counted board passes the same check.",
  "Stopped early: not all planned boards were run.",
  "The second Freerouting seed and the hybrid ran only on boards Freerouting left unfinished.",
  "The rule in our log had one more condition, left out here: at least one open router must finish 10 points more of all boards than the best single router. It would also fail: the gain is 0.",
]

[solvers]
free = ["freerouting"]
challengers = ["kicad-routing-tools", "freerouting-then-krt"]
optional = ["freerouting-then-krt"]
controls = {{ "freerouting-seed2" = "freerouting" }}

[rule]
fixed = "before the results (2026-12-26, our private log)"
min_open = 10
min_open_share = 0.0
min_solved_share = 0.3333
''')
# 2. with the clean-up script
rows = []
for n, v in H.items():
    for s, m in (('fr', 'freerouting+clean-up'), ('krt', 'kicad-routing-tools+clean-up')):
        if s in v and (v[s]['clean'] or s + 'fix' in v or v[s].get('why')): b = best(v, s, lambda x: x['clean']); rows.append(row(n, m, b or v.get(s + 'fix', v[s]), b))
dump('boards-with-clean-up', rows, f'''
title = "Circuit-board routing, free routers plus a short clean-up script"
question = "What is left open once a public script adds the missing copper spokes?"
kind = "finish"
planned = {len(H)}
notes = [
  "Same boards and check as boards-as-routed.",
  "The clean-up script was written after we had seen the first failures: most were pads with one copper spoke to a ground pour where KiCad asks for two.",
  "Stopped early: not all planned boards were run.",
]

[solvers]
free = ["freerouting+clean-up", "kicad-routing-tools+clean-up"]

[rule]
fixed = "after the results: the numbers are those of the ground-layer study, applied here for comparison"
min_open = 10
min_open_share = 0.3333
''')
# 3. ground-layer cap
rows, pool = [], 0
for n, v in H.items():
    i, h = info(n), v['human']
    if i['layers'] != 2 or i['ref'] not in ('F.Cu', 'B.Cu') or len(i['gnd']) != 1 or h['ref_mm'] * 1000 <= 200 * h['tree_mm']: continue
    pool += 1; f = lambda x: x['clean'] and x['ref_mm'] * 1000 <= 200 * x['tree_mm']
    for s, m in (('fr', 'freerouting'), ('krt', 'kicad-routing-tools'), ('frl', 'freerouting-told'), ('krtb', 'kicad-routing-tools-told')):
        if s in v:
            b = best(v, s, f); x = b or v[s]; rows.append(row(n, m, x, b, **({'ground_share': round(x['ref_mm'] / x['tree_mm'], 3)} if x.get('tree_mm') else {})))
dump('boards-ground-cap', rows, f'''
title = "Circuit-board routing with a cap on ground-layer track"
question = "If the buyer also limits track on the ground layer to 20 %, do the free routers fail?"
kind = "finish"
planned = {pool}
notes = [
  "Contract: clean in KiCad 9.0.9, and signal track on the ground layer at most 20 % of the shortest wiring length. The human layout of every board breaks the cap.",
  "'told' means the same free router with one setting: track on the ground layer costs 8 times as much. No other cost was tried.",
  "After the first 5 boards we ran kicad-routing-tools-told again with its flag --escalation board, because without it the router broke board minimums. The older runs are not counted.",
  "Each result is the better of the router's output and that output after the clean-up script.",
  "Stopped early: with the boards left, the rule could not be met any more.",
]

[solvers]
free = ["freerouting", "kicad-routing-tools", "freerouting-told", "kicad-routing-tools-told"]

[rule]
fixed = "before any result of the 'told' routers (2026-12-26, our private log); the clean-up script joined after the first boards"
min_open = 10
min_open_share = 0.3333
''')
# 4, 5. quantum circuits
G = 'runs/gatecut/'; Q = {}
NAME = dict(qkN='qiskit-l3', qk5N='qiskit-l3-5x-time', tkQ='tket-then-qiskit', gpQ='tket-pauli-then-qiskit', zxQ='pyzx-then-qiskit', tkR='tket', car='car', gpC='tket-pauli-then-car')
def add(f, m):
    for r in map(json.loads, open(G + f)):
        s = m(r)
        if not s: continue
        ok = bool(r.get('n2')) and isinstance(r.get('v'), (int, float)) and abs(r['v'] - 1) <= 1e-6; k = r['c'], s
        if k not in Q or ok and (not Q[k]['ok'] or r['n2'] < Q[k]['value']): Q[k] = dict(task=r['c'], solver=s, ok=ok, value=r.get('n2') if ok else None, seconds=r.get('sec'))
for f in ('first/results.jsonl', 'first/held.jsonl'): add(f, lambda r: NAME.get(r['m']))
first = list(Q.values())
for f in ('quspect/qs.jsonl', 'quspect/qs2.jsonl'): add(f, lambda r: 'quspect')
add('quspect/ham5.jsonl', lambda r: 'quspect-tuned')
def quantum(title, q, fixed, free, notes, max_s): return f'''
title = "{title}"
question = "{q}"
kind = "score"
better = "lower"
unit = "two-qubit gates"
planned = 26
notes = [
  "Task: rewrite a circuit of 9 to 20 qubits for the 156-qubit IBM Heron map with fewer two-qubit gates. 17 circuits were chosen first, 9 were made after our router was frozen.",
  "About 5 s of search per tool and circuit on one core; the longest run took {max_s} s, apart from the control with five times the time. ok means a random-state simulation gives the same result within 1e-6.",
{notes}]

[solvers]
free = {json.dumps(free)}
challengers = ["car", "tket-pauli-then-car"]
optional = {json.dumps([x for x in ("tket", "tket-pauli-then-car", "quspect-tuned") if x in free + ["tket-pauli-then-car"]])}
{'families = { "quspect" = ["quspect", "quspect-tuned"] }' if 'quspect' in free else '# one entry per free tool; no tool has two settings here'}
controls = {{ "qiskit-l3-5x-time" = "qiskit-l3" }}

[rule]
fixed = "{fixed}"
min_gain = 0.10
min_share = 0.5
'''
F = ['qiskit-l3', 'tket', 'tket-then-qiskit', 'tket-pauli-then-qiskit', 'pyzx-then-qiskit']
dump('quantum-first-try', first, quantum('Quantum circuits, our first try', 'Does our router CAR beat the free compilers we knew about?', 'after these results', F, '  "This is the mistake: one free compiler, quspect, was missing from the list.",\n  "Where our two solvers were worse, the saving counts as 0. Without that rule the mean saving would be 9.9 %. Our own compiler alone would use 5.4 % more gates than the free tools.",\n', '9.5'))
dump('quantum-fair', list(Q.values()), quantum('Quantum circuits, with the free tool we had missed', 'Is the gain still there once quspect is in the floor?', 'after the first try, before we knew quspect; written for 20 new circuits, which we never ran', F + ['quspect', 'quspect-tuned'], '  "Where our two solvers were worse, the saving counts as 0. Without that rule they would use 6.2 % more gates than the free tools.",\n  "quspect-tuned: its own public functions chosen by circuit family, run on 6 circuits only, all 6 over 5 s (5.4 to 14.4 s).",\n  "Still missing from the floor: BQSKit and 2QAN. They could only shrink the gain.",\n', '14.4'))
