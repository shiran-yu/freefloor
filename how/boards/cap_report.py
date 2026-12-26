"""Capped-ground-layer test on the second sample: who finishes clean with at most CAP permille of the minimum wiring length on the ground layer?"""
import collections, json, sys
import pathlib
B = collections.defaultdict(dict)
for r in map(json.loads, open('runs/pcbraw/results.jsonl')): B[r['board']][r['solver']] = r
def info(n): return json.load(open(f'data/pcbraw/open/{n}.info.json'))
def ok(r, cap): return bool(r and r['clean'] and r['ref_mm'] * 1000 <= cap * r['tree_mm'])
def met(v, s, cap): return ok(v[s], cap) or ok(v.get(s + 'fix'), cap)   # with the public clean-up
HOUSE = ('fr', 'krt', 'frl', 'krtb')
for cap in (100, 200, 300):
    P = {n: v for n, v in B.items() if v.get('human', {}).get('clean') and (i := info(n))['layers'] == 2 and len(i['gnd']) == 1 and i['ref'] in ('F.Cu', 'B.Cu') and not ok(v['human'], cap)}
    done = {n: v for n, v in P.items() if all(s in v for s in HOUSE)}; left = [n for n, v in done.items() if not any(met(v, s, cap) for s in HOUSE)]
    print(f'cap {cap}: pool {len(P)}, routed {len(done)}, met by', {s: sum(met(v, s, cap) for v in done.values()) for s in HOUSE}, f'| left open {len(left)}', '(gate: a third and >= 10)' if cap == 200 else '')
    if cap == 200:
        for n in left: print('  open:', n[:44], done[n]['human']['pads'], 'pads', {s: ('clean' if done[n][s]['clean'] else [done[n][s].get('unconnected'), done[n][s].get('errors')], round(done[n][s].get('ref_mm', 0) / max(done[n][s].get('tree_mm', 1), 1), 2)) for s in HOUSE})
