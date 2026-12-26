import sys; sys.argv=["x","none"]; exec(open("WORKDIR/src/bench.py").read().split("only=sys.argv")[0])
# Qiskit's own commuting-gate router (the free tool made for QAOA), on a line of the device, then level 3
from qiskit.transpiler.passes.routing.commuting_2q_gate_routing import SwapStrategy,Commuting2qGateRouter,FindCommutingPauliEvolutions
from qiskit.circuit.library import PauliEvolutionGate; from qiskit.quantum_info import SparsePauliOp; from qiskit.transpiler import PassManager
import networkx as nx, random
def longline(n):
    G=nx.Graph([tuple(e) for e in ESET]); r=random.Random(1)
    while 1:
        p=[r.choice(list(G))]
        while len(p)<n:
            f=[x for x in G[p[-1]] if x not in p]
            if not f: break
            p.append(r.choice(f))
        if len(p)==n: return p
for n,s in((16,1),(20,2),(18,11)):
    E=list(nx.random_regular_graph(3,n,seed=s).edges); t=time.time(); best=None; r=random.Random(0); k=0
    while time.time()-t<5:
        m=list(range(n)); r.shuffle(m); k+=1
        c=QuantumCircuit(n)
        for l in range(1):
            c.append(PauliEvolutionGate(SparsePauliOp.from_sparse_list([("ZZ",[m[a],m[b]],1.) for a,b in E],n),.2),range(n)); c.rx(.7-.2*l,range(n))
        pm=PassManager([FindCommutingPauliEvolutions(),Commuting2qGateRouter(SwapStrategy.from_line(list(range(n))))]); q=pm.run(c).decompose(reps=1)
        far=[i.operation.name for i in q.data if len(i.qubits)==2 and abs(q.find_bit(i.qubits[0]).index-q.find_bit(i.qubits[1]).index)!=1]
        if k==1: print('not on the line',far[:3],len(far),q.count_ops())
        line=longline(n); assert all(frozenset(x) in ESET for x in zip(line,line[1:]))
        f=transpile(q,basis_gates=["cz","rz","sx","x"],coupling_map=CM,initial_layout=line,routing_method="none",optimization_level=3,num_processes=1)
        best=min(best or 10**9,n2(f))
    print("qaoa3",n,"commuting router, one layer, best of",k,best,"-> two layers",2*best,flush=True)
