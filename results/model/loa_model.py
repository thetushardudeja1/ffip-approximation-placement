"""Operand-conditioned error model for the REAL LOA (no zero-mean / independence-
from-operand assumption), M=4 K=8, operands U[-64,64).  Everything is computed by
enumeration of the adder's truth table, then compared with golden-model Monte Carlo.
FIP D:  delta = p^q^ - pq; (p^,p) and (q^,q) are independent, so
        E[d]  = E[p^]E[q^]-E[p]E[q];  E[d^2] = E[p^2]^2 -2E[p^p]^2 + E[p2]^2
        output: mean P*E[d], var P*Var(d).
FFIP D: state error is propagated as a Markov chain over (exact cross-sum, state),
        conditioned on the stationary a."""
import csv,os,numpy as np
def add(x,y,L):
    if L<=0:return x+y
    m=(1<<L)-1;h=1<<(L-1);return x+y-((x&m)&(y&m))+((x&h&y)<<1)
w9=lambda v:((v+256)&511)-256
P=4;v=np.arange(-64,64);A,B=np.meshgrid(v,v,indexing='ij');O=os.path.dirname(os.path.abspath(__file__))
def two(ph,p,w=None):
    E=lambda z:np.average(z,weights=w)
    m=E(ph*1.)**2-E(p*1.)**2; s=E(ph*1.*ph)**2-2*E(ph*1.*p)**2+E(p*1.*p)**2
    return P*m,np.sqrt(P*(s-m*m)+(P*m)**2)
rows=[]
for L in (2,4,6,8):
    e=add(A,B,L)-(A+B); mean,rm=two(add(A,B,L),A+B)
    indep=np.sqrt(P*(2*e.var()*((A+B)**2.).mean()+e.var()**2))      # Eq. (9), variance only
    rng=np.random.default_rng(1);a=rng.integers(-64,64,(200000,8));b=rng.integers(-64,64,(200000,8))
    d=(add(a[:,::2],b[:,1::2],L)*add(a[:,1::2],b[:,::2],L)-(a[:,::2]+b[:,1::2])*(a[:,1::2]+b[:,::2])).sum(1)
    rows.append(['FIP',L,0,e.mean(),e.std(),indep,mean,rm,d.mean(),np.sqrt((d*1.*d).mean())])
# FFIP: chain state (b, s); one sparse transition matrix, 128 starting values of a
import scipy.sparse as sp
def ffip(L,Rmax):
    S=np.arange(-256,256); r=[];c=[]
    for b in range(128):
        for b2 in range(128):
            r.append(b*512+S+256); c.append(b2*512+w9(add(S,np.int64(b2-b),L))+256)
    r=np.concatenate(r);c=np.concatenate(c)
    X=sp.csr_matrix((np.full(len(r),1/128,np.float32),(c,r)),shape=(65536,65536))
    T=np.zeros((65536,128),np.float32); s0=w9(add(A,B,L))+256
    for a in range(128): T[np.arange(128)*512+s0[a],a]=1/128
    e1=(A+B).mean();e2=((A+B)**2.).mean(); sv=np.tile(S,128).astype(np.float64); out=[]
    ex=(A+B).T.astype(np.float64)                      # exact sum [b,a]
    for n in range(Rmax):
        D=T.astype(np.float64)/128; ph=sv@D.sum(1); p2=(sv*sv)@D.sum(1)
        cr=((D*sv[:,None]).reshape(128,512,128).sum(1)*ex).sum()
        m=ph*ph-e1*e1; s2=p2*p2-2*cr*cr+e2*e2; out.append((P*m,P*(s2-m*m)+(P*m)**2))
        if n<Rmax-1: T=X@T
    return np.array(out)
def mc(L,N,R,T=400):
    rng=np.random.default_rng(2);a=rng.integers(-64,64,(T,8));b=rng.integers(-64,64,(T,8,N));D=[]
    for n in range(N):
        s=n==0 or(R and n%R==0); d=b[:,:,n]-(0 if s else b[:,:,n-1])
        if s:p,q=a[:,::2],a[:,1::2]
        p=w9(add(p,d[:,1::2],L));q=w9(add(q,d[:,::2],L))
        D.append((p*q-(a[:,::2]+b[:,1::2,n])*(a[:,1::2]+b[:,::2,n])).sum(1))
    D=np.array(D)*1.;return D.mean(),np.sqrt((D*D).mean())
import sys
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(2) as ex: res=dict(zip((2,4),ex.map(lambda L:ffip(L,16),(2,4))))
for L in (2,4):
    for R in (1,4,16):
        o=res[L][:R]; mm,mr=mc(L,16,R,20000)
        rows.append(['FFIP',L,R,'','','',o[:,0].mean(),np.sqrt(o[:,1].mean()),mm,mr])
with open(O+'/loa_model.csv','w',newline='') as h:
    w=csv.writer(h);w.writerow('algebra,L,R,adder_mean,adder_std,rmse_indep_model,mean_pred,rmse_pred,mean_mc,rmse_mc'.split(','));w.writerows(rows)
for r in rows: print(*[f'{z:.2f}' if isinstance(z,float) else z for z in r])
