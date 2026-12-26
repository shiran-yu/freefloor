import pickle, time, numpy as np
from qiskit import transpile, QuantumCircuit
from qiskit.transpiler import CouplingMap
D="WORKDIR"
def heavyhex():
    from qiskit_ibm_runtime.fake_provider import FakeFez
    return FakeFez().configuration().coupling_map
EDGES=[tuple(e) for e in heavyhex()]
CM=CouplingMap([list(e) for e in EDGES]); CM.make_symmetric()
ESET={frozenset(e) for e in EDGES}
def n2(c): return sum(1 for i in c.data if len(i.qubits)==2)
def apply(st,U,qs,n):
    k=len(qs); st=st.reshape((2,)*n); ax=[n-1-q for q in reversed(qs)]   # little endian, U as qiskit
    st=np.tensordot(U.reshape((2,)*(2*k)),st,axes=(list(range(k,2*k)),ax))
    return np.moveaxis(st,list(range(k)),ax)
def run(c,st,idx,n):
    from qiskit.circuit.library import CXGate,CZGate
    for i in c.data:
        qs=[idx[c.find_bit(q).index] for q in i.qubits]
        st=apply(st,i.operation.to_matrix(),qs,n)
    return st*np.exp(1j*float(c.global_phase))
def check(orig,phys,l0,l1,coupled=True,seed=7,maxq=23):
    """Random-state check. Spare qubits join as |0> and leave when they are |0> again. Returns overlap or a reason."""
    n=orig.num_qubits
    if len(set(l0))!=n or len(set(l1))!=n: return "bad layout"
    r=np.random.default_rng(seed); s=r.normal(size=2**n)+1j*r.normal(size=2**n); s/=np.linalg.norm(s)
    st=s.reshape((2,)*n); act=[l0[n-1-a] for a in range(n)]   # act[axis] = physical qubit
    for i in phys.data:
        q=[phys.find_bit(x).index for x in i.qubits]
        if len(q)>2 or i.operation.name in("measure","reset"): return "bad gate"
        if len(q)==2 and coupled and frozenset(q) not in ESET: return f"not coupled {q}"
        for p in q:
            if p not in act: st=np.stack([st,np.zeros_like(st)]); act.insert(0,p)
        if len(act)>maxq: return f"too wide {len(act)}"
        k=len(q); ax=[act.index(p) for p in reversed(q)]
        st=np.moveaxis(np.tensordot(i.operation.to_matrix().reshape((2,)*(2*k)),st,axes=(list(range(k,2*k)),ax)),list(range(k)),ax)
        if len(act)>n:
            for p in q:
                a=act.index(p); one=np.take(st,1,axis=a)
                if len(act)>n and np.vdot(one,one).real<1e-18: st=np.take(st,0,axis=a); act.pop(a)
    for p in [p for p in act if p not in set(l1)]:
        a=act.index(p); st=np.take(st,0,axis=a); act.pop(a)
    for p in l1:
        if p not in act: return "output qubit empty"
    st=np.transpose(st,[act.index(l1[n-1-a]) for a in range(n)]).reshape(-1)
    want=run(orig,s,list(range(n)),n).reshape(-1)
    return float(abs(np.vdot(want,st))**2)
def qk(c,seed,coupled=True,**k):
    """Qiskit level 3. Returns circuit, l0, l1."""
    kw=dict(coupling_map=CM) if coupled else {}
    o=transpile(c,basis_gates=["cz","rz","sx","x"],optimization_level=3,seed_transpiler=seed,num_processes=1,**kw,**k)
    n=c.num_qubits
    if o.layout is None: return o,list(range(n)),list(range(n))
    l0=o.layout.initial_index_layout(filter_ancillas=True); l1=o.layout.final_index_layout(filter_ancillas=True)
    return o,list(l0),list(l1)
