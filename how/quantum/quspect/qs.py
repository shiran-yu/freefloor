"""quspect on the same circuits, same device map, same random-state check. One circuit per process."""
import sys,json,time,pickle,resource; sys.path.insert(0,"WORKDIR/src")
from lib import *
from quspect import QuantumCircuit as Q
from quspect.transpiler import CompilationTarget, transpile as qt
corp,name,lev,tl=sys.argv[1],sys.argv[2],int(sys.argv[3]),float(sys.argv[4]); seed=int(sys.argv[5]) if len(sys.argv)>5 else 0
c=pickle.load(open("WORKDIR/"+corp,"rb"))[name]
o=QuantumCircuit(c.num_qubits); o.compose(c,range(c.num_qubits),inplace=True); c=o
q=Q()
for i in c.data:
    a=[c.find_bit(x).index for x in i.qubits]
    if i.operation.name=="cx": q.cx(*a)
    else: q.u3(*[float(p) for p in i.operation.params],*a)
t=time.time(); r=qt(q,CompilationTarget.from_coupling_map(CM.size(),[tuple(e) for e in EDGES],native_gates={"cz","rz","sx","x"}),optimization_level=lev,seed=seed,time_limit=tl or None); sec=time.time()-t
p=QuantumCircuit(CM.size())
for i in r.circuit.instructions:
    getattr(p,i.gate.name.lower())(*[float(x) for x in (getattr(i.gate,"params",None) or [])],*i.qubits)
v=check(c,p,r.initial_layout,r.final_layout)
print(json.dumps(dict(c=name,m=f"qsp{lev}",tl=tl,seed=seed,n2=n2(p),sec=round(sec,1),v=v,appr=r.stats.approximated_operations,sel=r.stats.selected,mb=resource.getrusage(0).ru_maxrss//1024)))
