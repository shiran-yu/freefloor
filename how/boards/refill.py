"""Inside the KiCad image: recompute old pours. refill.py SHARD OF. One process per board, because the filler can hang."""
import glob, os, subprocess, sys
i, n = int(sys.argv[1]), int(sys.argv[2]); bad = []
ONE = "import pcbnew,sys;p=sys.argv[1];b=pcbnew.LoadBoard(p);pcbnew.ZONE_FILLER(b).Fill(b.Zones());pcbnew.SaveBoard(p,b)"
for p in sorted(glob.glob('/work/v9/*/*.kicad_pcb'))[i::n]:
    if os.path.exists(p + '.filled'): continue
    try: ok = subprocess.run(['python3', '-c', ONE, p], capture_output=True, timeout=25).returncode == 0
    except subprocess.TimeoutExpired: ok = False
    open(p + '.filled', 'w').write(str(ok))
