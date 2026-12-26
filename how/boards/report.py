"""Summarise runs/bench/results.jsonl against the go/no-go rule in notes/plan.md."""
import collections, json, statistics as st, sys
D = sys.argv[1] if len(sys.argv) > 1 else 'bench'
R = collections.defaultdict(dict)
for l in open(f'runs/{D}/results.jsonl'): r = json.loads(l); R[r['board']][r['solver']] = r
B = {n: v for n, v in R.items() if v.get('human', {}).get('clean') and 'fr' in v and 'krt' in v and (v['fr']['clean'] or 'mix' in v)}
print('human clean', sum(v.get('human', {}).get('clean', False) for v in R.values()), 'of', len(R), '| fully routed', len(B))
for t in ('easy', 'medium', 'hard', 'all'):
    S = [v for v in B.values() if t in (v['human']['tier'], 'all')]
    if S: print(f'{t:7s} n={len(S):3d}', {s: f"{sum(v.get(s, {}).get('clean', False) for v in S)}" for s in ('fr', 'krt')}, 'any', sum(any(v.get(s, {}).get('clean') for s in ('fr', 'krt', 'fr2', 'mix')) for v in S))
C = {s: sum(v[s]['clean'] for v in B.values()) for s in ('fr', 'krt')}; U = sum(v['fr']['clean'] or v['krt']['clean'] or v.get('mix', {}).get('clean', False) for v in B.values())
print(f'any minus best single: {(U - max(C.values())) / max(len(B), 1):.3f} (gate 0.10)')
F = [v for v in B.values() if not v['fr']['clean']]
print('Freerouting failed', len(F), '| finished by', {s: sum(v.get(s, {}).get('clean', False) for v in F) for s in ('fr2', 'krt', 'mix')}, '| krt or mix', sum(any(v.get(s, {}).get('clean') for s in ('krt', 'mix')) for v in F))
P = [v for v in B.values() if v['fr']['clean'] and v['krt']['clean']]
if P: print('both clean', len(P), '| krt/fr length', round(st.median(v['krt']['mm'] / max(v['fr']['mm'], .1) for v in P), 3), '| human/fr length', round(st.median(v['human']['mm'] / max(v['fr']['mm'], .1) for v in P), 3), '| extra vias of krt', st.median(v['krt']['vias'] - v['fr']['vias'] for v in P))
for n, v in sorted(R.items()):
    if v.get('fr') and not v['fr']['clean'] and v.get('human', {}).get('clean'): print(' ', v['human']['tier'], n[:40], v['human']['pads'], 'pads', {s: ('ok' if x['clean'] else (x.get('unconnected'), x.get('errors'), x.get('why'), x.get('rc'))) for s, x in v.items() if s != 'human'})
if any('frfix' in v or 'krtfix' in v for v in B.values()):   # added after the first 12 boards, see notes/plan.md
    P = {n: v for n, v in B.items() if all(v[s]['clean'] or s + 'fix' in v for s in ('fr', 'krt'))}; g = lambda v, s: v[s]['clean'] or v.get(s + 'fix', {}).get('clean', False)
    print(f'with the public clean-up, {len(P)} boards: fr {sum(g(v, "fr") for v in P.values())}, krt {sum(g(v, "krt") for v in P.values())}, any {sum(g(v, "fr") or g(v, "krt") for v in P.values())}; left', [n[:40] for n, v in P.items() if not (g(v, 'fr') or g(v, 'krt'))])
