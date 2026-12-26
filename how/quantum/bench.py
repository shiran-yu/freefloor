"""Resumable. Each call works at most 50 s. Results: results.jsonl, one line per circuit and method."""
import sys,os,json,re,warnings; warnings.filterwarnings("ignore")
sys.path.insert(0,"WORKDIR/src")
T00=__import__("time").time()
from car import *
from pytket.extensions.qiskit import qiskit_to_tk,tk_to_qiskit
from pytket.passes import *; from pytket.architecture import Architecture; from pytket import OpType
from pytket.placement import GraphPlacement
from qiskit import qasm2
import pyzx as zx
B=float(os.environ.get("B","5")); OUT=D+"/"+os.environ.get("OUT","results.jsonl"); S0=int(os.environ.get("S0","0"))
def perm(tk):
    p=tk.implicit_qubit_permutation(); f=[p[q].index[0] for q in tk.qubits]; return [f.index(i) for i in range(len(f))]
def viaqk(pre,p,b,t0):
    """pre: logical circuit equal to the original up to wire permutation p."""
    best=None;k=0
    while best is None or time.time()-t0<b:
        o,a,z=qk(pre,S0+k); k+=1
        if best is None or n2(o)<n2(best[0]): best=(o,a,[z[p[v]] for v in range(len(z))])
    return best+(k,)
def m_qk1(c): return qk(c,S0)+(1,)
def m_qkN(c): return viaqk(c,list(range(c.num_qubits)),B,time.time())
def m_qk5N(c): return viaqk(c,list(range(c.num_qubits)),5*B,time.time())
def m_tkQ(c):
    t=time.time(); k=qiskit_to_tk(c); FullPeepholeOptimise().apply(k); return viaqk(tk_to_qiskit(k,replace_implicit_swaps=False),perm(k),B,t)
def m_gpQ(c):
    t=time.time(); k=qiskit_to_tk(c); AutoRebase({OpType.CX,OpType.Rz,OpType.Rx,OpType.H}).apply(k); GreedyPauliSimp(thread_timeout=20,only_reduce=False).apply(k); FullPeepholeOptimise().apply(k); return viaqk(tk_to_qiskit(k,replace_implicit_swaps=False),perm(k),B,t)
def m_zxQ(c):
    t=time.time(); q=transpile(c,basis_gates=["cx","rz","h","sx","x"],optimization_level=1); q=transpile(q,basis_gates=["cx","rz","h"],optimization_level=1)
    z=zx.Circuit.from_qasm(re.sub(r"\d[\d.]*e-\d+",lambda m:f"{float(m[0]):.15f}",qasm2.dumps(q))).to_basic_gates(); g=z.to_graph(); g=zx.simplify.teleport_reduce(g)
    z2=zx.basic_optimization(zx.Circuit.from_graph(g).to_basic_gates()).to_basic_gates()
    return viaqk(qasm2.loads(z2.to_qasm(),custom_instructions=qasm2.LEGACY_CUSTOM_INSTRUCTIONS),list(range(c.num_qubits)),B,t)
def m_tkR(c):
    k=qiskit_to_tk(c); FullPeepholeOptimise().apply(k); ar=Architecture(EDGES)
    cu=__import__("pytket.predicates",fromlist=["CompilationUnit"]).CompilationUnit(k)
    DefaultMappingPass(ar).apply(cu); DecomposeSwapsToCXs(ar,False).apply(cu); CliffordSimp(False).apply(cu); KAKDecomposition(allow_swaps=False).apply(cu)
    r=cu.circuit; n=len(ar.nodes)
    im,fm=cu.initial_map,cu.final_map
    q=QuantumCircuit(CM.size()); s=tk_to_qiskit(r,replace_implicit_swaps=False); ids=list(range(s.num_qubits))
    # qubit order of the converted circuit follows the sorted registers
    q.compose(s,ids,inplace=True); ip={b:a for a,b in r.implicit_qubit_permutation().items()}
    f=lambda u:u.index[0]
    return transpile(q,basis_gates=["cz","rz","sx","x"],optimization_level=1),[f(im[x]) for x in k.qubits],[f(ip.get(fm[x],fm[x])) for x in k.qubits],1
def m_car(c): return car(c,B,S0)+(1,)
def m_gpC(c):
    k=qiskit_to_tk(c); AutoRebase({OpType.CX,OpType.Rz,OpType.Rx,OpType.H}).apply(k); GreedyPauliSimp(thread_timeout=20,only_reduce=False).apply(k); FullPeepholeOptimise().apply(k); p=perm(k)
    o,a,z=car(transpile(tk_to_qiskit(k,replace_implicit_swaps=False),basis_gates=["cx","u"],optimization_level=0),B,S0); return o,a,[z[p[v]] for v in range(len(z))],1
M=dict(gpC=m_gpC,qk1=m_qk1,qkN=m_qkN,tkQ=m_tkQ,gpQ=m_gpQ,zxQ=m_zxQ,tkR=m_tkR,car=m_car,qk5N=m_qk5N)
C=pickle.load(open(D+"/"+os.environ.get("CORP","corpus.pkl"),"rb")); done=set()
for _n,_c in C.items():
    _q=QuantumCircuit(_c.num_qubits); _q.compose(_c,range(_c.num_qubits),inplace=True); C[_n]=_q
C.pop("h_qpe_13",None)
if os.path.exists(OUT): done={(r["c"],r["m"]) for r in map(json.loads,open(OUT))}
only=sys.argv[1:] 
todo=[(n,m) for n in C for m in M if (n,m) not in done and (not only or m in only)]
for n,m in todo:
    need=(5*B if m=="qk5N" else B)+4
    if time.time()-T00+need>57: continue
    P=D+"/pending"; key=f"{n} {m}"
    if os.path.exists(P) and open(P).read()==key:
        os.remove(P); open(OUT,"a").write(json.dumps(dict(c=n,m=m,err="timeout 60 s"))+"\n"); continue
    open(P,"w").write(key)
    t=time.time()
    try: o,a,b,k=M[m](C[n]); t1=time.time()-t; r=dict(c=n,m=m,n2=n2(o),runs=k,sec=round(t1,1),v=check(C[n],o,a,b),n0=n2(C[n]))
    except Exception as e: r=dict(c=n,m=m,err=repr(e)[:200],sec=round(time.time()-t,1))
    open(OUT,"a").write(json.dumps(r)+"\n"); os.remove(P)
print("left",len([1 for x in todo])-0, "sec",round(time.time()-T00))
