"""Runs inside the KiCad image, /work = data/pcbench. kc.py strip NAME... | kc.py apply NAME SOLVER | kc.py judge SOLVER NAME..."""
import collections, json, math, os, re, shutil, subprocess, sys
import pcbnew
H, U, R = 'newdrc/{}/processed_v9', 'open/{}', 'routed/{}/{}'

GND = re.compile(r'(^|/|_)([ADPS]?GND[AD]?|VSS|Earth|GNDPWR)$', re.I)

def ref_layer(b):
    """The outer layer with fewer surface-mount pads (tie: B.Cu). Tracks on it cut the ground pour."""
    k = collections.Counter(l for p in b.GetPads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for l in (pcbnew.F_Cu, pcbnew.B_Cu) if p.IsOnLayer(l))
    return pcbnew.F_Cu if k[pcbnew.F_Cu] < k[pcbnew.B_Cu] else pcbnew.B_Cu

def tree_mm(b):
    """Sum over non-ground nets of the minimum spanning tree between pad centres."""
    nets, total = collections.defaultdict(list), 0
    for p in b.GetPads():
        if p.GetNetname() and not GND.search(p.GetNetname()): nets[p.GetNetname()].append((p.GetCenter().x, p.GetCenter().y))
    for P in nets.values():
        d = [math.dist(P[0], q) for q in P]; left = set(range(1, len(P)))
        while left:
            i = min(left, key=d.__getitem__); left.remove(i); total += d[i]
            for j in left: d[j] = min(d[j], math.dist(P[i], P[j]))
    return total / 1e6

def strip(n):
    """Remove all routing; keep parts, zones, outline."""
    b = pcbnew.LoadBoard(H.format(n) + '.kicad_pcb')
    for t in list(b.GetTracks()): b.Delete(t)
    for z in list(b.Zones()):
        if z.IsTeardropArea(): b.Delete(z)
        else: z.UnFill()
    seen = set()   # the DSN export refuses empty or repeated part references
    for i, f in enumerate(b.GetFootprints()):
        if not f.GetReference() or f.GetReference() in seen or '*' in f.GetReference(): f.SetReference(f'NN{i}')
        seen.add(f.GetReference())
    os.makedirs('open', exist_ok=True)
    u = U.format(n)
    shutil.copy(H.format(n) + '.kicad_pro', u + '.kicad_pro')
    pcbnew.SaveBoard(u + '.kicad_pcb', b)
    ok = pcbnew.ExportSpecctraDSN(b, u + '.dsn')
    json.dump(dict(ref=b.GetLayerName(ref_layer(b)), layers=b.GetCopperLayerCount(), gnd=sorted({z.GetNetname() for z in b.Zones() if GND.search(z.GetNetname())})), open(u + '.info.json', 'w'))
    return ok

def apply(n, s):
    """Freerouting session file -> KiCad board."""
    b = pcbnew.LoadBoard(U.format(n) + '.kicad_pcb')
    ok = pcbnew.ImportSpecctraSES(b, R.format(s, n) + '.ses')
    pcbnew.SaveBoard(R.format(s, n) + '.kicad_pcb', b)
    return ok

def judge(n, s):
    """Copy only tracks, vias and new copper pours onto the clean board, refill zones, run KiCad's rule check with the board's own project file."""
    f = H.format(n) + '.kicad_pcb' if s == 'human' else R.format(s, n) + '.kicad_pcb'
    if not os.path.exists(f): return dict(board=n, solver=s, clean=False, why='no file')
    src, b = pcbnew.LoadBoard(f), pcbnew.LoadBoard(U.format(n) + '.kicad_pcb')
    nets, mm, vias, ref, ref_mm = b.GetNetsByName(), 0, 0, ref_layer(b), 0
    for t in list(src.GetTracks()):
        c = t.Duplicate(); name = t.GetNetname()
        c.SetParent(b); c.SetNet(nets[name] if name in nets else b.FindNet(0)); b.Add(c)
        if t.Type() == pcbnew.PCB_VIA_T: vias += 1
        else:
            mm += t.GetLength() / 1e6
            if t.GetLayer() == ref and not GND.search(name): ref_mm += t.GetLength() / 1e6
    own, pours = {z.m_Uuid.AsString() for z in b.Zones()}, 0
    have = {(z.GetNetname(), l) for z in b.Zones() if not z.GetIsRuleArea() for l in z.GetLayerSet().Seq()}   # the board's own pours win over a second one of the same net
    for z in list(src.Zones()) if s != 'human' else []:
        if z.m_Uuid.AsString() in own or z.GetIsRuleArea() or z.IsTeardropArea() or z.GetNetname() not in nets or all((z.GetNetname(), l) in have for l in z.GetLayerSet().Seq()): continue
        c = z.Duplicate(); c.SetParent(b); c.SetNet(nets[z.GetNetname()]); b.Add(c); pours += 1
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    o = f'judged/{s}/{n}'; os.makedirs(os.path.dirname(o), exist_ok=True)
    shutil.copy(H.format(n) + '.kicad_pro', o + '.kicad_pro'); pcbnew.SaveBoard(o + '.kicad_pcb', b)
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-error', '-o', o + '.json', o + '.kicad_pcb'], capture_output=True, timeout=120)
    d = json.load(open(o + '.json')); e = collections.Counter(v['type'] for v in d['violations']); u = len(d['unconnected_items'])
    return dict(board=n, solver=s, clean=not e and not u, errors=dict(e), unconnected=u, mm=round(mm, 1), vias=vias, pours=pours, ref=b.GetLayerName(ref), ref_mm=round(ref_mm, 1), tree_mm=round(tree_mm(b), 1),
                layers=b.GetCopperLayerCount(), pads=len(list(b.GetPads())))

def drc(b, o):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(o + '.kicad_pcb', b)
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-error', '-o', o + '.json', o + '.kicad_pcb'], capture_output=True, timeout=120)
    d = json.load(open(o + '.json')); return d['violations'], d['unconnected_items']

def fix(n, s, to):
    """Simple public clean-up: short copper spokes (and a via) at pads that KiCad reports as starved or cut off from a pour; spokes that cause an error are taken out again."""
    b = pcbnew.LoadBoard(f'judged/{s}/{n}.kicad_pcb'); o = R.format(to, n); os.makedirs(os.path.dirname(o), exist_ok=True); shutil.copy(H.format(n) + '.kicad_pro', o + '.kicad_pro')
    ds = b.GetDesignSettings().m_NetSettings.GetDefaultNetclass(); w, vd, vh = ds.GetTrackWidth(), ds.GetViaDiameter(), ds.GetViaDrill(); mine = {}
    for rnd in range(3):
        V, C = drc(b, o); ids = {i['uuid'] for v in V if v['type'] == 'starved_thermal' for i in v['items']} | {i['uuid'] for v in C for i in v['items']}
        pads = [p for p in b.GetPads() if p.m_Uuid.AsString() in ids and p.GetNetname()]
        if not pads: break
        for p in pads:
            c, r = p.GetPosition(), max(p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight()) // 2
            for L in [l for l in p.GetLayerSet().CuStack() if l in (pcbnew.F_Cu, pcbnew.B_Cu)]:
                for k in range(8):
                    a = math.pi * k / 4 + rnd * math.pi / 8; q = pcbnew.VECTOR2I(int(c.x + math.cos(a) * (r + 900000 + rnd * 400000)), int(c.y + math.sin(a) * (r + 900000 + rnd * 400000)))
                    t = pcbnew.PCB_TRACK(b); t.SetStart(c); t.SetEnd(q); t.SetWidth(w); t.SetLayer(L); t.SetNet(p.GetNet()); b.Add(t); g = [t]
                    if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and k % 2 == 0:
                        v = pcbnew.PCB_VIA(b); v.SetPosition(q); v.SetWidth(vd); v.SetDrill(vh); v.SetNet(p.GetNet()); b.Add(v); g.append(v)
                    for x in g: mine[x.m_Uuid.AsString()] = g
        for _ in range(4):
            V, C = drc(b, o); bad = {i['uuid'] for v in V if v['type'] != 'starved_thermal' for i in v['items']} & set(mine)
            if not bad: break
            for g in {id(mine[u]): mine[u] for u in bad}.values():
                for x in g: mine.pop(x.m_Uuid.AsString()); b.Delete(x)
    drc(b, o)

if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if c == 'strip':
        for n in a: print(json.dumps([n, strip(n)]))
    elif c == 'apply': print(json.dumps(apply(*a)))
    elif c == 'fix': fix(*a)
    elif c == 'judge':
        for n in a[1:]:
            try: r = judge(n, a[0])
            except Exception as x: r = dict(board=n, solver=a[0], clean=False, why=repr(x)[:200])
            print(json.dumps(r), flush=True)
