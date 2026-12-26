"""Held-out set, written after the router was frozen."""
import sys; src=open("WORKDIR/src/corpus.py").read()
pre=src.split("out={}")[0]; exec(pre); out={}
exec("def evo"+src.split("def evo")[1].split("g=nx.")[0])
from qiskit.circuit.library import CDKMRippleCarryAdder,DraperQFTAdder,phase_estimation,grover_operator
from qiskit import transpile
rnd=random.Random(77)
def qaoa(nm,n,E):
    c=QuantumCircuit(n); c.h(range(n))
    for l in range(2):
        for a,b in E: c.rzz(.35+l*.27,a,b)
        c.rx(.8-l*.3,range(n))
    out[nm]=base(c)
qaoa("h_qaoa3_18",18,nx.random_regular_graph(3,18,seed=11).edges); qaoa("h_qaoaER_14",14,nx.gnp_random_graph(14,.35,seed=12).edges)
E=list(nx.convert_node_labels_to_integers(nx.grid_2d_graph(3,6)).edges)
evo("h_tfim_3x6",18,[("ZZ",[a,b],1.) for a,b in E]+[("X",[i],.6) for i in range(18)],reps=2)
E=[(i,(i+d)%14) for d in(1,2) for i in range(14)]; evo("h_heisJ1J2_14",14,[(p,sorted(e),1.) for e in E for p in("XX","YY","ZZ")])
T=[]
for _ in range(14):
    q=sorted(rnd.sample(range(14),rnd.randint(2,6))); T.append(("".join(rnd.choice("XYZ") for _ in q),q,rnd.uniform(.1,.6)))
evo("h_pauli_14",14,T)
out["h_cdkm_8"]=base(transpile(CDKMRippleCarryAdder(8),basis_gates=["cx","u"],optimization_level=0))
out["h_draper_7"]=base(transpile(DraperQFTAdder(7),basis_gates=["cx","u"],optimization_level=0))
u=QuantumCircuit(1); u.p(2.3,0); out["h_qpe_13"]=base(phase_estimation(12,u).decompose(reps=3))
o=QuantumCircuit(9); o.mcp(math.pi if 0 else 3.141592653589793,list(range(8)),8); out["h_grover_9"]=base(grover_operator(o).decompose(reps=2))
out["h_su2_circ_16"]=base(efficient_su2(16,entanglement="circular",reps=3).assign_parameters([.1*(k%31)+.07 for k in range(128)]))
pickle.dump(out,open(D+"/held.pkl","wb"))
for k,c in out.items(): print(k,c.num_qubits,c.num_ancillas if hasattr(c,"num_ancillas") else "",c.count_ops())
