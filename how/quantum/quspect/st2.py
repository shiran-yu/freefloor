import json,math,collections,sys
O="WORKDIR/"; D="WORKDIR/"
gm=lambda x:math.exp(sum(map(math.log,x))/len(x)); R=collections.defaultdict(dict)
for f in(O+"results.jsonl",O+"held.jsonl",D+"qs2.jsonl",D+"ham5.jsonl",D+"ham25.jsonl"):
    for l in open(f):
        r=json.loads(l)
        if isinstance(r.get("v"),float) and r["v"]>1-1e-6: R[r["c"]][r["m"]]=r["n2"]
        elif f.startswith(D): print("bad",r)
new=sys.argv[1:]; free=["qkN","tkQ","gpQ","zxQ","tkR"]+new
for c,d in R.items(): print(f"{c:16}",{m:d.get(m) for m in free+["car"]})
def rep(t,R):
    print("==",t,len(R)); f=lambda ms,d:min([d[m] for m in ms if m in d],default=None)
    for a,b,n in[(["qspN"],["tkQ"],"quspect/tkQ"),(["qspN"],["car"],"quspect/CAR"),(["car"],["qspN"],"CAR/quspect"),(free,["qspN"],"all free/quspect"),(free+["car"],["qspN"],"all free+CAR/quspect"),(free+["car"],free,"all free+CAR/all free"),(free+["car","gpC"],free,"same +gpC")]:
        x=[f(a,d)/f(b,d) for d in R.values() if f(a,d) and f(b,d)]; print(f"  {n:26} geomean {gm(x):.3f} median {sorted(x)[len(x)//2]:.3f} n {len(x)}  >=10% fewer {sum(i<=.9 for i in x)}  fewer {sum(i<1 for i in x)}")
    print("  winners",collections.Counter(min(free+["car"],key=lambda m:d.get(m,1e9)) for d in R.values()))
H=[k for k in R if k.startswith("h_")]
rep("all",R); rep("held",{k:R[k] for k in H}); rep("no su2_full",{k:v for k,v in R.items() if k!="su2_full_12"}); twoloc=[k for k in R if "qaoa" in k or "tfim" in k or "heis" in k.lower()]; rep("not 2-local Hamiltonian",{k:v for k,v in R.items() if k not in twoloc and k!="su2_full_12"})
