"""CAR: commutation-aware router. Any order that respects non-commuting pairs is legal, and a SWAP that lands
on a pair with a pending block costs one or two extra CX instead of three."""
import numpy as np, random, time
from lib import *
from qiskit.circuit.library import UnitaryGate
DIST=np.array(CM.distance_matrix); NB={}
for e in ESET:
    a,b=tuple(e); NB.setdefault(a,[]).append(b); NB.setdefault(b,[]).append(a)
SW=np.eye(4)[[0,2,1,3]].astype(complex)
def blocks(c):
    """Merge neighbouring gates on one pair. A block starts and ends with a 2q gate; other 1q gates stay alone."""
    out=[]; last={}; pend={}
    def flush1(q):
        for U in pend.pop(q,[]): out.append([(q,),U])
    for i in c.data:
        q=tuple(c.find_bit(x).index for x in i.qubits); U=i.operation.to_matrix()
        if len(q)==1:
            if pend.get(q[0]): pend[q[0]]=[U@pend[q[0]][0]]
            else: pend[q[0]]=[U]
            continue
        a,b=q; k=last.get(a)
        if k is not None and k==last.get(b) and set(out[k][0])=={a,b}:
            qa,qb=out[k][0]; M=out[k][1]
            u0=pend.pop(qa,[np.eye(2)])[0]; u1=pend.pop(qb,[np.eye(2)])[0]
            if (a,b)!=(qa,qb): U=SW@U@SW
            out[k][1]=U@np.kron(u1,u0)@M
        else:
            flush1(a); flush1(b); out.append([(a,b),U]); last[a]=last[b]=len(out)-1
    for q in list(pend): flush1(q)
    return out
def commute(x,y):
    qs=sorted(set(x[0])|set(y[0])); n=len(qs); I=np.eye(2**n,dtype=complex)
    f=lambda g,M:np.stack([apply(M[:,j],g[1],[qs.index(q) for q in g[0]],n).reshape(-1) for j in range(2**n)],1)
    return np.abs(f(x,f(y,I))-f(y,f(x,I))).max()<1e-9
def deps(B):
    pre=[set() for _ in B]
    for j in range(len(B)):
        for i in range(j):
            if set(B[i][0])&set(B[j][0]) and not commute(B[i],B[j]): pre[j].add(i)
    return pre
def route(B,pre,l2p,rnd,wE=.5,bonus=.6):
    N=DIST.shape[0]; l=list(l2p); p2l=[-1]*N
    for v,p in enumerate(l): p2l[p]=v
    left=[len(s) for s in pre]; suc=[[] for _ in B]
    for j,s in enumerate(pre):
        for i in s: suc[i].append(j)
    ready={i for i in range(len(B)) if left[i]==0}; ops=[]; lastpair={}; decay=np.ones(N); stall=0; ns=0
    def look():
        e=[]; fr=list(ready); seen=set()
        for d in range(2):
            fr=[j for i in fr for j in suc[i] if j not in seen]
            seen|=set(fr); e+=[j for j in fr if len(B[j][0])==2]
            if len(e)>20: break
        return e[:20]
    while ready:
        prog=True
        while prog:
            prog=False
            for i in sorted(ready,key=lambda _:rnd.random()):
                q=[l[v] for v in B[i][0]]
                if len(q)==1 or DIST[q[0]][q[1]]<=1:
                    ops.append((q,B[i][1])); ready.discard(i); prog=True
                    if len(q)==2: lastpair[q[0]]=lastpair[q[1]]=frozenset(q)
                    for j in suc[i]:
                        left[j]-=1
                        if left[j]==0: ready.add(j)
                    decay[:]=1; stall=0
        F=[i for i in ready if len(B[i][0])==2]
        if not F: continue
        E=look(); best=None; cand=set()
        for i in F:
            for v in B[i][0]:
                for nb in NB[l[v]]: cand.add(frozenset((l[v],nb)))
        if stall>25:   # walk the nearest pair together
            i=min(F,key=lambda i:DIST[l[B[i][0][0]]][l[B[i][0][1]]]); a,b=[l[v] for v in B[i][0]]
            n=min(NB[a],key=lambda n:DIST[n][b]); best=(0,frozenset((a,n)))
        else:
            for s in cand:
                a,b=tuple(s); m={a:b,b:a}; g=lambda i:DIST[m.get(l[B[i][0][0]],l[B[i][0][0]])][m.get(l[B[i][0][1]],l[B[i][0][1]])]
                h=sum(g(i) for i in F)/len(F)+(wE*sum(g(i) for i in E)/len(E) if E else 0)
                h*=max(decay[a],decay[b])
                if lastpair.get(a)==s==lastpair.get(b): h-=bonus/len(F)**.5
                h+=rnd.random()*1e-3
                if best is None or h<best[0]: best=(h,s)
        a,b=tuple(best[1]); ops.append(([a,b],SW)); ns+=1; stall+=1
        va,vb=p2l[a],p2l[b]; p2l[a],p2l[b]=vb,va
        if va>=0:l[va]=b
        if vb>=0:l[vb]=a
        lastpair[a]=lastpair[b]=best[1]; decay[a]+=.01; decay[b]+=.01
    return ops,l,ns
def finish(ops,seed=0):
    c=QuantumCircuit(DIST.shape[0])
    for q,U in ops: c.append(UnitaryGate(U),q)
    return transpile(c,basis_gates=["cz","rz","sx","x"],coupling_map=CM,initial_layout=list(range(c.num_qubits)),
        optimization_level=3,layout_method="trivial",routing_method="none",seed_transpiler=seed,num_processes=1)
def car(c,budget,seed=0,seeds_from=None):
    t0=time.time(); rnd=random.Random(seed); B=blocks(c); pre=deps(B)
    nn=len(B); rp=[set() for _ in B]
    for j,s in enumerate(pre):
        for i in s: rp[nn-1-i].add(nn-1-j)
    RB=[[b[0],b[1]] for b in reversed(B)]; best=None; k=0
    while time.time()-t0<budget or best is None:
        o,l0,_=qk(c,seed*1000+k) if k%3==0 else (None,best[2] if k%3==1 else None,None)
        if l0 is None:
            l0=list(best[2]); a=rnd.randrange(len(l0)); fr=[p for v in l0 for p in NB[v] if p not in l0]
            if fr: l0[a]=rnd.choice(fr)
        cands=[]
        for _ in range(3):
            ops,l1,ns=route(B,pre,l0,rnd,wE=rnd.choice([.3,.5,.8]),bonus=rnd.choice([.3,.6,1.]))
            cands.append((ns,ops,l0,l1)); _,l0b,_=route(RB,rp,l1,rnd); l0=l0b
        for ns,ops,a,b in sorted(cands,key=lambda x:x[0])[:2]:
            f=finish(ops)
            if best is None or n2(f)<n2(best[1]): best=(k,f,a,b)
        k+=1
    return best[1],best[2],best[3]
