"""Exact large-circuit check: a circuit = ordered Pauli rotations, then a Clifford. Sound, not complete. No statevector."""
import math
PI2=math.pi/2
def mul(a,b): return (a[0]^b[0],a[1]^b[1],(a[2]+b[2]+2*(bin(a[1]&b[0]).count("1")))%4)
def form(c,l0=None):
    n=c.num_qubits; home={p:v for v,p in enumerate(l0)} if l0 else {q:q for q in range(n)}
    k=len(home); 
    for q in range(n):
        if q not in home: home[q]=k; k+=1
    X=[(1<<home[q],0,0) for q in range(n)]; Z=[(0,1<<home[q],0) for q in range(n)]; R=[]
    ph=lambda p,k:(p[0],p[1],(p[2]+k)%4)
    def rz(q,t,ax):
        t=math.remainder(t,4*math.pi); m=round(t/PI2)
        if abs(t-m*PI2)>1e-9:
            m=0; p=ax[q]; y=bin(p[0]&p[1]).count("1"); s=(p[2]-y)%4; R.append([p[0],p[1],t if s==0 else -t]); return
        for _ in range(m%4):
            if ax is Z: X[q]=ph(mul(Z[q],X[q]),1)
            else: Z[q]=ph(mul(X[q],Z[q]),1)
    for i in c.data:
        q=[c.find_bit(x).index for x in i.qubits]; g=i.operation.name; a=q[0]
        if g=="rz": rz(a,float(i.operation.params[0]),Z)
        elif g=="rx": rz(a,float(i.operation.params[0]),X)
        elif g=="sx": rz(a,PI2,X)
        elif g=="x": rz(a,math.pi,X)
        elif g=="h": X[a],Z[a]=Z[a],X[a]
        elif g=="cx": b=q[1]; X[a]=mul(X[a],X[b]); Z[b]=mul(Z[a],Z[b])
        elif g=="cz": b=q[1]; X[a],X[b]=mul(X[a],Z[b]),mul(X[b],Z[a])
        else: raise ValueError(g)
    return fold(R),X,Z
com=lambda a,b:(bin(a[0]&b[1]).count("1")+bin(a[1]&b[0]).count("1"))%2==0
def fold(R):
    o=[]
    for r in R:
        for j in range(len(o)-1,-1,-1):
            if o[j][0]==r[0] and o[j][1]==r[1]:
                o[j][2]+=r[2]
                if abs(math.remainder(o[j][2],2*math.pi))<1e-9: o.pop(j)
                break
            if not com(o[j],r): o.append(list(r)); break
        else: o.append(list(r))
    return o
def same(a,b,l0,l1,tol=1e-7):
    A,XA,ZA=form(a); B,XB,ZB=form(b,l0)
    if len(A)!=len(B): return False,f"rotations {len(A)} vs {len(B)}"
    for r in A:
        for j,s in enumerate(B):
            if s[0]==r[0] and s[1]==r[1] and abs(math.remainder(r[2]-s[2],2*math.pi))<tol: B.pop(j); break
            if not com(s,r): return False,"order or angle"
        else: return False,"missing rotation"
    ok=all(XA[v]==XB[l1[v]] and ZA[v]==ZB[l1[v]] for v in range(a.num_qubits)); return ok,"" if ok else "clifford part"
