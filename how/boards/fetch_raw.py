"""Second sample: original board files with their ground pours. The boards of the first sample plus EXTRA more from the hard pool. Usage: fetch_raw.py EXTRA"""
import concurrent.futures as cf, json, pathlib, random, re, sys, urllib.parse, urllib.request
split = json.load(open('data/pcbworld/src/configs/datasets/d3.json')); first = json.load(open('data/pcbench/sample.json'))['boards']
have = set(sum(first.values(), [])); pool = sorted((set(split['hard']['train']) | set(split['hard']['test'])) - have)
pick = {t: list(v) for t, v in first.items()}; pick['hard'] += random.Random(2).sample(pool, int(sys.argv[1]))
def get(b):
    n = b.split('_', 1)[1]; d = pathlib.Path('data/pcbraw/PCBs', n); d.mkdir(parents=True, exist_ok=True)
    for f, g in (('raw.kicad_pcb', 'processed.kicad_pcb'), ('final.json', 'final.json'), ('metadata.json', 'metadata.json')):
        if not (d / g).exists():
            try: (d / g).write_bytes(urllib.request.urlopen('https://raw.githubusercontent.com/PCBench/PCBench/HEAD/PCBs/' + urllib.parse.quote(f'{n}/{f}'), timeout=25).read())
            except Exception as e: return b, f, str(e)
    t = (d / 'processed.kicad_pcb').read_text(errors='replace')
    return bool(re.search(r'\(zone[^\n]*\(net_name "?/?(GND|DGND|AGND|VSS|GNDA|GNDD|Earth)', t, re.I)) or '(filled_polygon' in t
with cf.ThreadPoolExecutor(12) as ex: r = {b: x for t in pick for b, x in zip(pick[t], ex.map(get, pick[t]))}
bad = [x for x in r.values() if isinstance(x, tuple)]
keep = {t: [b for b in v if r[b] is True] for t, v in pick.items()}
json.dump({'boards': keep}, open('data/pcbraw/sample.json', 'w'), indent=1)
import shutil
for v in pick.values():
    for b in v:
        if r[b] is not True: shutil.rmtree('data/pcbraw/PCBs/' + b.split('_', 1)[1])
print('with pours', {t: len(v) for t, v in keep.items()}, 'failed', bad[:3])
