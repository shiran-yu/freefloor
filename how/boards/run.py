"""Headroom bench: route the sampled boards with each open router and judge all of them with KiCad.
Resume-safe: one JSON line per (board, solver) in runs/bench/results.jsonl. Usage: run.py BUDGET_SECONDS [DATASET]. Exit 0 = all done, 3 = budget used, 4 = low memory."""
import json, os, pathlib, random, shutil, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[2]; D = sys.argv[2] if len(sys.argv) > 2 else 'pcbench'   # pcbench: pours removed; pcbraw: original boards with pours
W = ROOT / 'data' / D; OUT = ROOT / 'runs' / ('bench' if D == 'pcbench' else D)
CAP = 180   # seconds of routing per board, the same for every router
# fr2: Freerouting again with another seed (control: is it only more compute?). mix: KRT finishes Freerouting's board. Both only where fr failed.
# (krtl rows in the results are an older krtb without --escalation board; not counted)
# frl, krtb: the same two routers told to stay off the ground layer (cost 8 there), only on two-layer boards of the second sample with one ground pour net
SOLVERS = ('human', 'fr', 'krt', 'frl', 'krtb', 'fr2', 'mix')
end = time.time() + float(sys.argv[1])
KC = [str(ROOT / 'src/tools/kicad.sh'), str(W), 'python3', 'kc.py']

# freerouting-cli is a wrapper that cuts the network (src/bench/freerouting-cli.sh), because the tool sends usage statistics by default
SBOX = ['bwrap', '--unshare-net', '--die-with-parent', '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp', '--bind', str(W), str(W)]

def mem_gib():
    return int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1]) / 2**20

def run(cmd, log=None, cap=60):
    """Return (exit code or 'timeout', seconds)."""
    t = time.time(); f = open(log, 'w') if log else subprocess.DEVNULL
    try: rc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=cap, cwd=W).returncode
    except subprocess.TimeoutExpired: rc = 'timeout'
    return rc, round(time.time() - t, 1)

def info(n):
    p = W / 'open' / f'{n}.info.json'
    return json.load(open(p)) if p.exists() else {}

def told_dsn(u, ref):
    rule = lambda l, d: f'(layer_rule {l} (active on) (preferred_direction {d}) (preferred_direction_trace_costs {8 if l == ref else 1}.0) (against_preferred_direction_trace_costs {8 if l == ref else 1.2}))'
    head = '(autoroute_settings (fanout off) (autoroute on) (postroute off) (vias on) (via_costs 50) (plane_via_costs 5) (start_ripup_costs 100) (start_pass_no 1) '
    t = pathlib.Path(f'{u}.dsn').read_text(); x = t.replace('    (boundary', '    ' + head + rule('F.Cu', 'horizontal') + ' ' + rule('B.Cu', 'vertical') + ')\n    (boundary', 1); assert x != t
    pathlib.Path(f'{u}.told.dsn').write_text(x); return f'{u}.told.dsn'

def route(n, s):
    o = W / 'routed' / s / n; o.parent.mkdir(parents=True, exist_ok=True); u = W / 'open' / n
    for x in ('.ses', '.kicad_pcb'): o.with_name(n + x).unlink(missing_ok=True)
    if s in ('fr', 'fr2', 'frl'):
        r = run([str(ROOT / 'data/freerouting/cli/freerouting-cli'), '-de', f'{told_dsn(u, info(n)["ref"]) if s == "frl" else str(u) + ".dsn"}+{u}.kicad_pro+{u}.kicad_pcb', '-do', f'{o}.ses',
                 '--router.max_threads=3', f'--router.job_timeout=00:{CAP // 60:02d}:{CAP % 60:02d}'] + (['--router.autorouter.item_order_seed=2'] if s == 'fr2' else []),
                OUT / f'logs/{s}-{n}.log', CAP + 30)
        if o.with_name(n + '.ses').exists(): run(KC + ['apply', n, s])
        return r
    if s == 'krtb':
        K, i, w = str(ROOT / 'data/krt'), info(n), f'{o}.told'; pathlib.Path(w).mkdir(exist_ok=True); shutil.copy(f'{u}.kicad_pro', f'{o}.kicad_pro')
        for x in '12': shutil.copy(f'{u}.kicad_pro', f'{w}/{x}.kicad_pro')
        cost = ['8', '1'] if i['ref'] == 'F.Cu' else ['1', '8']
        return run(SBOX + ['--bind', K, K, 'sh', '-ec', 'P="$1/venv/bin/python"; R="$1/src/py_router"; g="$5"; "$P" "$R/route_planes.py" "$2" "$3/1.kicad_pcb" --nets "$g" --plane-layers "$6" --escalation board; '
                           '"$P" "$R/route.py" "$3/1.kicad_pcb" "$3/2.kicad_pcb" --nets "*" --no-bga-zones --escalation board --class-track-widths --layers F.Cu B.Cu --layer-costs "$7" "$8"; "$P" "$R/pour_last.py" "$3/2.kicad_pcb" "$4" --net "$g"',
                           'x', K, f'{u}.kicad_pcb', w, f'{o}.kicad_pcb', i['gnd'][0], i['ref'], *cost], OUT / f'logs/{s}-{n}.log', CAP + 30)
    src = W / 'routed/fr' / n if s == 'mix' else u
    if not pathlib.Path(f'{src}.kicad_pcb').exists(): return 'no input', 0
    if s == 'mix': shutil.copy(f'{u}.kicad_pro', f'{src}.kicad_pro')
    shutil.copy(f'{u}.kicad_pro', f'{o}.kicad_pro'); K = str(ROOT / 'data/krt')
    return run(SBOX + ['--bind', K, K, f'{K}/venv/bin/python', f'{K}/src/py_router/autoroute.py', '--keep-placement', '--board-rules', '--no-bus-step'] + (['--finish'] if s == 'mix' else []) +
               [f'{src}.kicad_pcb', f'{o}.kicad_pcb'], OUT / f'logs/{s}-{n}.log', CAP + 30)

(OUT / 'logs').mkdir(parents=True, exist_ok=True); shutil.copy(ROOT / 'src/bench/kc.py', W / 'kc.py')
res = OUT / 'results.jsonl'
rows = [json.loads(l) for l in open(res)] if res.exists() else []
done = {(r['board'], r['solver']) for r in rows}; human = {r['board']: r['clean'] for r in rows if r['solver'] == 'human'}; fr = {r['board']: r['clean'] for r in rows if r['solver'] == 'fr'}
tier = {b.split('_', 1)[1]: t for t, v in json.load(open(W / 'sample.json'))['boards'].items() for b in v}
order = sorted(n for n in tier if (W / 'newdrc' / n / 'processed_v9.kicad_pcb').exists()); random.Random(1).shuffle(order)
# the pool of the ground-layer cap test goes first, so the go/no-go question is answered early
hr = {r['board']: r for r in rows if r['solver'] == 'human' and r['clean']}
pool = [n for n in order if n in hr and info(n).get('layers') == 2 and info(n)['ref'] in ('F.Cu', 'B.Cu') and len(info(n)['gnd']) == 1 and hr[n]['ref_mm'] * 1000 > 200 * hr[n]['tree_mm']]
for s, n in [('human', n) for n in order] + [(s, n) for n in pool for s in ('fr', 'krt', 'frl', 'krtb')] + [(s, n) for n in order for s in SOLVERS[1:]]:
    if (n, s) in done or (s != 'human' and not human.get(n)): continue   # only boards whose human layout passes
    if s in ('frl', 'krtb') and not (D == 'pcbraw' and info(n).get('layers') == 2 and info(n)['ref'] in ('F.Cu', 'B.Cu') and len(info(n).get('gnd', [])) == 1): continue
    if s in ('fr2', 'mix') and fr.get(n, True): continue
    if time.time() + (15 if s == 'human' else CAP + 75) > end: sys.exit(3)
    if mem_gib() < 2: sys.exit(4)
    rc, sec = ('-', 0) if s == 'human' else route(n, s)
    p = subprocess.run(KC + ['judge', s, n], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    l = [x for x in p.stdout.splitlines() if x.startswith('{')]
    r = json.loads(l[-1]) if l else dict(board=n, solver=s, clean=False, why='judge died')
    if s == 'human': human[n] = r['clean']
    if s == 'fr': fr[n] = r['clean']
    r.update(tier=tier[n], rc=rc, sec=sec)
    done.add((n, s))
    with open(res, 'a') as f: f.write(json.dumps(r) + '\n')
