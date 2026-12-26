"""Corpus, fixed before any result. Final measurements and barriers stripped; skipped if mid-circuit ops."""
import glob, os, pickle, random, sys
import networkx as nx
from qiskit import QuantumCircuit, qasm2
from qiskit.circuit.library import PauliEvolutionGate, efficient_su2
from qiskit.synthesis import SuzukiTrotter
from qiskit.quantum_info import SparsePauliOp
from qiskit.transpiler import PassManager
D="WORKDIR"
def base(c):
    from qiskit import transpile
    return transpile(c, basis_gates=["cx","u"], optimization_level=0)
def strip(c):
    c=c.copy(); c.remove_final_measurements(inplace=True)
    o=QuantumCircuit(c.num_qubits)
    for i in c.data:
        if i.operation.name=="barrier": continue
        if i.operation.name in("measure","reset") or getattr(i.operation,"condition",None) is not None or i.operation.name=="if_else": return None
        o.append(i.operation,[c.find_bit(q).index for q in i.qubits])
    return o
out={}
for d in sorted(glob.glob(D+"/dl/QASMBench/medium/*")):
    n=os.path.basename(d); f=f"{d}/{n}.qasm"
    if not os.path.exists(f) or os.path.getsize(f)>150000: print("skip size",n); continue
    try: c=strip(qasm2.load(f,custom_instructions=qasm2.LEGACY_CUSTOM_INSTRUCTIONS))
    except Exception as e: print("skip parse",n,str(e)[:80]); continue
    if c is None: print("skip midcircuit",n); continue
    c=base(c); k=c.count_ops().get("cx",0)
    if c.num_qubits>20 or not 12<=k<=800: print("skip range",n,c.num_qubits,k); continue
    out[n]=c
def evo(name,n,terms,t=0.3,reps=1):
    op=SparsePauliOp.from_sparse_list(terms,n)
    c=QuantumCircuit(n); c.append(PauliEvolutionGate(op,t,synthesis=SuzukiTrotter(order=1,reps=reps,preserve_order=True)),range(n))
    out[name]=base(c.decompose())
g=nx.convert_node_labels_to_integers(nx.grid_2d_graph(4,4))
E=list(g.edges)
evo("heis_4x4",16,[(p,[a,b],1.0) for a,b in E for p in("XX","YY","ZZ")],reps=2)
evo("tfim_4x4",16,[("ZZ",[a,b],1.0) for a,b in E]+[("X",[i],.7) for i in range(16)],reps=3)
for n,s in((16,1),(20,2)):
    r=nx.random_regular_graph(3,n,seed=s); c=QuantumCircuit(n); c.h(range(n))
    for l in range(2):
        for a,b in r.edges: c.rzz(.4+l*.3,a,b)
        c.rx(.7-l*.2,range(n))
    out[f"qaoa3reg_{n}"]=base(c)
# Jordan-Wigner double and single excitations, the UCCSD building block
rnd=random.Random(3); T=[]
for _ in range(6):
    i,j,a,b=sorted(rnd.sample(range(12),4))
    for p in("XXXY","XXYX","XYXX","YXXX","YYYX","YYXY","YXYY","XYYY"):
        q=[i,*range(i+1,j),j,a,*range(a+1,b),b]
        s=p[0]+"Z"*(j-i-1)+p[1]+p[2]+"Z"*(b-a-1)+p[3]
        T.append((s,q,rnd.uniform(.1,.5)))
evo("ucc_12",12,T)
out["su2_full_12"]=base(efficient_su2(12,entanglement="full",reps=2).assign_parameters([.1*(k%29)+.05 for k in range(72)]))
pickle.dump(out,open(D+"/corpus.pkl","wb"))
for k,c in out.items(): print(k,c.num_qubits,c.count_ops().get("cx"))
