"""Run the simple public clean-up (kc.py fix) on every board a router left unclean, and judge it. Rows go to results.jsonl as solver frfix / krtfix. Resume-safe. Usage: polish.py SECONDS"""
import concurrent.futures as cf, json, subprocess, sys, time
end = time.time() + float(sys.argv[1]); out = 'runs/pcbraw/results.jsonl'; B = {(r['board'], r['solver']): r for r in map(json.loads, open(out))}
K = ['nice', '-n', '15', 'src/tools/kicad.sh', 'data/pcbraw', 'python3', 'kc.py']
def f(a):
    n, s = a; t = s + 'fix'; r0 = B[n, s]
    if time.time() > end: return None
    try: subprocess.run(K + ['fix', n, s, t], capture_output=True, stdin=subprocess.DEVNULL, timeout=60); rc = 0
    except subprocess.TimeoutExpired: rc = 'timeout'
    p = subprocess.run(K + ['judge', t, n], capture_output=True, text=True, stdin=subprocess.DEVNULL); l = [x for x in p.stdout.splitlines() if x.startswith('{')]
    r = json.loads(l[-1]) if l else dict(board=n, solver=t, clean=False, why='judge died'); r.update(tier=r0['tier'], rc=rc, sec=r0['sec']); return r
todo = [(n, s) for (n, s), r in B.items() if s in ('fr', 'krt', 'frl', 'krtb') and not r['clean'] and not r.get('why') and (n, s + 'fix') not in B]
with cf.ThreadPoolExecutor(3) as ex:
    for r in ex.map(f, todo):
        if r: open(out, 'a').write(json.dumps(r) + '\n'); print(r['solver'], r['board'][:38], r['clean'], r.get('unconnected'), r.get('errors'), r['rc'], flush=True)
