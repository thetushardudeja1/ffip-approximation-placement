import sys,numpy as np; sys.path.insert(0,'../../golden_model')
from ffip import classic_matmul,fip_matmul,DTYPE
from marlin_lut import make_lut_mult_error
from approx_ops import loa_add
import os; os.makedirs('stim',exist_ok=True)
M=K=16;N=400; r=np.random.default_rng(1)
a=r.integers(-64,64,(M,K)).astype(DTYPE); b=r.integers(-64,64,(K,N)).astype(DTYPE)
y=np.concatenate([b[:,:1],np.diff(b,axis=1)],1)
def h(v,w):
    x=0
    for i,e in enumerate(v): x|=(int(e)&((1<<w)-1))<<(i*w)
    return f'{x:0{(len(v)*w+3)//4}x}\n'
open('stim/a.hex','w',newline='').write(h(a.ravel(),8))
for n,m,w in(('b',b,8),('y',y,9)): open(f'stim/{n}.hex','w',newline='').writelines(h(m[:,j],w) for j in range(N))
def out(t,c): open(f'stim/exp_{t}.hex','w',newline='').writelines(h(c[:,j],28) for j in range(N))
ref=classic_matmul(a,b); out('exact',ref)
for L in(8,26,32,47):
    f=make_lut_mult_error(L); g=np.zeros((M,N),dtype=DTYPE)
    for k in range(K): g+=f(np.repeat(a[:,k][:,None],N,1),np.repeat(b[k][None],M,0)).astype(DTYPE)
    c=fip_matmul(a,b,mult_err=f)[0]; out(f'B{L}',g); out(f'C{L}',c)
    for t,z in(('classic',g),('FIP',c)): e=(z-ref)*1.; print(L,t,'rmse %.1f std %.1f mean %.1f'%((e*e).mean()**.5,e.std(),e.mean()))
al=(a[:,::2]*a[:,1::2]); be=(b[::2]*b[1::2]).sum(0)
def E(L,ax):
    return np.array([[loa_add(loa_add(int(ref[m,n]+al[m].sum()+be[n]),-int(ax[m]),28,L),-int(be[n]),28,L) for n in range(N)] for m in range(M)])
for L in(8,10): out(f'E{L}',E(L,al.sum(1)))
# ---- independent bit-exact models of the approximate restructured arrays ----
def w9(v): return ((v+256)&511)-256
Ld=2; pa=np.vectorize(lambda p,q:w9(loa_add(int(p),int(q),9,Ld)))
A0,A1,B0,B1=a[:,::2],a[:,1::2],b[::2],b[1::2]; alp=al.sum(1)
c=np.zeros((M,N),dtype=DTYPE); f=c.copy(); P,Q=A0,A1
for n in range(N):
    c[:,n]=(pa(A0,B1[None,:,n])*pa(A1,B0[None,:,n])).sum(1)-alp-be[n]
    d1=B1[:,n]-(B1[:,n-1] if n else 0); d0=B0[:,n]-(B0[:,n-1] if n else 0)
    P=pa(P,d1[None]); Q=pa(Q,d0[None]); f[:,n]=(P*Q).sum(1)-alp-be[n]
out('D2',c); out('FD2',f)
def chain(m,L):   # RTL order: chainin (+) (p0+p1 exact-width) per PE -- see pe.sv
    s=0
    for i in range(0,K//2,2):
        s=XIADD(s,int(al[m,i]),int(al[m,i+1]),L)
    return s
def w23(v): return ((v+(1<<22))&((1<<23)-1))-(1<<22)
XIADD=lambda s,p,q,L:w23(loa_add(w23(loa_add(p,q,23,L)),s,23,L))
x8=np.array([chain(m,8) for m in range(M)]); out('XI8',ref+(alp-x8)[:,None])
for t,z in(('D2',c),('FFIP_D2',f),('XI8',ref+(alp-x8)[:,None])): e=(z-ref)*1.; print(t,'rmse %.1f mean %.1f'%((e*e).mean()**.5,e.mean()))
