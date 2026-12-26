"""quspect level 3, best of seeds within B seconds. Resumable; stops before 57 s."""
import sys,json,time,pickle,os,resource; T0=time.time(); sys.path.insert(0,"WORKDIR/src")
from lib import *
from quspect import QuantumCircuit as Q
from quspect.transpiler import CompilationTarget, transpile as qt
B=float(os.environ.get("B","5")); tag=os.environ.get("TAG","qspN"); OUT=D+"/qs.jsonl"; TG=CompilationTarget.from_coupling_map(CM.size(),[tuple(e) for e in EDGES],native_gates={"cz","rz","sx","x"})
done={(r["c"],r["m"]) for r in map(json.loads,open(OUT))} if os.path.exists(OUT) else set(); left=0
for corp in("corpus.pkl","held.pkl"):
  for nm,c0 in pickle.load(open(D+"/../open-digital/"+corp,"rb")).items():
    if nm=="h_qpe_13" or (nm,tag) in done: continue
    if time.time()-T0+B+12>57: left+=1; continue
    P=D+"/pending"
    if os.path.exists(P) and open(P).read()==nm+tag:
        os.remove(P); open(OUT,"a").write(json.dumps(dict(c=nm,m=tag,err="timeout"))+"\n"); continue
    open(P,"w").write(nm+tag)
    c=QuantumCircuit(c0.num_qubits); c.compose(c0,range(c0.num_qubits),inplace=True); q=Q()
    for i in c.data:
        a=[c.find_bit(x).index for x in i.qubits]
        q.cx(*a) if i.operation.name=="cx" else q.u3(*[float(p) for p in i.operation.params],*a)
    t=time.time(); best=None; k=0; one=None
    while best is None or time.time()-t<B:
        r=qt(q,TG,optimization_level=3,seed=k,time_limit=B); k+=1; one=one or r.stats.two_qubit_gates
        if best is None or r.stats.two_qubit_gates<best.stats.two_qubit_gates: best=r
    sec=time.time()-t; p=QuantumCircuit(CM.size())
    for i in best.circuit.instructions: getattr(p,i.gate.name.lower())(*[float(x) for x in (getattr(i.gate,"params",None) or [])],*i.qubits)
    r=dict(c=nm,m=tag,n2=n2(p),first=one,runs=k,sec=round(sec,1),v=check(c,p,best.initial_layout,best.final_layout),appr=best.stats.approximated_operations,mb=resource.getrusage(0).ru_maxrss//1024)
    open(OUT,"a").write(json.dumps(r)+"\n"); print(r["c"],r["n2"],one,k,r["sec"],r["v"]>1-1e-6,flush=True); os.remove(P)
print("left",left)
