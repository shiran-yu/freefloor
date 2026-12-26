"""Free quspect on the commuting family: (net) its Pauli-network synthesis, (shuf) its router on random orders of the ZZ gates."""
import sys,json,time,pickle,random; T0=time.time(); sys.path.insert(0,"WORKDIR/src")
from lib import *; import networkx as nx
from quspect import QuantumCircuit as Q
from quspect.transpiler import CompilationTarget, transpile as qt
from quspect.hamsim import synthesize_network
from quspect.hamsim._compile import NETWORK_CONFIGS
nm,arm,B=sys.argv[1],sys.argv[2],float(sys.argv[3])
E=[tuple(e) for e in EDGES]; TG=CompilationTarget.from_coupling_map(CM.size(),E,native_gates={"cz","rz","sx","x"}); g2=lambda a,b:list(nx.convert_node_labels_to_integers(nx.grid_2d_graph(a,b)).edges)
reg=lambda n,s:list(nx.random_regular_graph(3,n,seed=s).edges)
S=dict(qaoa3reg_16=(16,reg(16,1),1,[.4,.7],[.7,.5]),qaoa3reg_20=(20,reg(20,2),1,[.4,.7],[.7,.5]),h_qaoa3_18=(18,reg(18,11),1,[.35,.62],[.8,.5]),h_qaoaER_14=(14,list(nx.gnp_random_graph(14,.35,seed=12).edges),1,[.35,.62],[.8,.5]),
 tfim_4x4=(16,g2(4,4),0,[.2]*3,[.14]*3),h_tfim_3x6=(18,g2(3,6),0,[.3]*2,[.18]*2))
n,ed,had,ga,be=S[nm]; rnd=random.Random(5)
c=pickle.load(open(D+"/../open-digital/"+("held.pkl" if nm[0]=="h" else "corpus.pkl"),"rb"))[nm]
o=QuantumCircuit(n); o.compose(c,range(n),inplace=True)
def toq(sh):
    q=Q()
    if had: [q.h(i) for i in range(n)]
    for a,b in zip(ga,be):
        L=list(ed); rnd.shuffle(L) if sh else 0
        for x,y in L: q.rzz(a,x,y)
        for i in range(n): q.rx(b,i)
    return q
def fin(r,l0,l1):
    p=QuantumCircuit(CM.size())
    for i in r.instructions: getattr(p,i.gate.name.lower())(*[float(x) for x in (getattr(i.gate,"params",None) or [])],*i.qubits)
    return p,l0,l1
best=None; k=0; t=time.time()
if arm=="tuned": rot=[]
rots=[]
for a,b in zip(ga,be): rots+=[("ZZ",(x,y),a/2) for x,y in ed]+[("X",(i,),b/2) for i in range(n)]
while best is None or time.time()-t<B:
    if arm=="shuf":
        r=qt(toq(k>0),TG,optimization_level=3,seed=k,time_limit=1.5); cand=(r.stats.two_qubit_gates,r.circuit,r.initial_layout,r.final_layout)
    else:
        lay=qt(toq(True),TG,optimization_level=2,seed=k).initial_layout; cand=None
        for cfg in NETWORK_CONFIGS:
            w,f,nw,d,bm,bb=cfg; r=synthesize_network(rots,CM.size(),E,lay,window=w,front=f,next_weight=nw,decay=d,block_mode=bm,block_bias=bb,finalize_permutation=True)
            if cand is None or r.num_cx<cand[0]: cand=(r.num_cx,r,lay)
        q=Q(); [q.h(lay[i]) for i in range(n)] if had else 0
        for i in cand[1].circuit.instructions: q.append(i.gate,i.qubits)
        fp=cand[1].final_permutation; z=qt(q,TG,optimization_level=2,seed=0,initial_layout=list(range(q.num_qubits)))
        l0=[z.initial_layout[p] for p in lay]; l1=[z.final_layout[fp[p]] for p in lay]; cand=(z.stats.two_qubit_gates,z.circuit,l0,l1)
    k+=1
    if best is None or cand[0]<best[0]: best=cand
p,l0,l1=fin(*best[1:]); v=check(o,p,l0,l1)
print(json.dumps(dict(c=nm,m=arm,n2=n2(p),runs=k,sec=round(time.time()-t,1),v=v)))
