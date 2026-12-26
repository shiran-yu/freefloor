"""Download a seeded, size-stratified sample of PCBench boards. Usage: fetch.py N_PER_TIER [SEED]
Boards keep their own licences, so they stay in data/ and are never committed."""
import concurrent.futures as cf, json, pathlib, random, sys, urllib.parse, urllib.request
n, seed = int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1
split = json.load(open('data/pcbworld/src/configs/datasets/d3.json'))
rng = random.Random(seed)
pick = {t: sorted(rng.sample(sorted(set(split[t]['train']) | set(split[t]['test'])), n)) for t in ('easy', 'medium', 'hard')}
json.dump({'seed': seed, 'boards': pick}, open('data/pcbench/sample.json', 'w'), indent=1)
def get(b):
    name = b.split('_', 1)[1]
    d = pathlib.Path('data/pcbench/PCBs', name); d.mkdir(parents=True, exist_ok=True)
    for f in ('processed.kicad_pcb', 'final.json', 'metadata.json'):
        if (d / f).exists(): continue
        u = 'https://raw.githubusercontent.com/PCBench/PCBench/HEAD/PCBs/' + urllib.parse.quote(f'{name}/{f}')
        try: (d / f).write_bytes(urllib.request.urlopen(u, timeout=20).read())
        except Exception as e: return b, f, str(e)
bad = [r for r in cf.ThreadPoolExecutor(12).map(get, sum(pick.values(), [])) if r]
print({t: len(v) for t, v in pick.items()}, 'failed', bad[:5])
