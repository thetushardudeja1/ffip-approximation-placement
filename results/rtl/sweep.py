"""RTL error sweep on the free-running arrays, M=4 K=8 N=400, 6 seeds = 9600 outputs/point.
usage: sweep.py <cocotb_sim dir (a scratch copy)> <out dir>"""
import os,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
H,O=map(os.path.abspath,sys.argv[1:3]); J=[]
for m in (0,1):
    J.append((m,0,0,0,0))
    for L in (2,4,6,8): J+=[(m,L,0,0,0),(m,0,L,0,0),(m,0,0,L,0)]
J+=[(1,L,0,0,r) for L in (2,4) for r in (1,4,16,64)]
def go(j):
    m,d,e,x,r=j; t=f'm{m}_d{d}e{e}x{x}_r{r}'; f=f'{O}/{t}.csv'
    env=dict(os.environ,SA_RESULT_FILE=f,SA_SEEDS='1,2,3,4,5,6',PYTHONIOENCODING='utf-8')
    if os.path.exists(f): os.remove(f)
    p=subprocess.run([sys.executable,'run_systolic_array_ff.py','--m','4','--k','8','--n','400','--modes',str(m),'--preadd',str(d),'--corr',str(e),'--xi',str(x),'--reseed',str(r)],cwd=H,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
    open(f'{O}/{t}.log','w',encoding='utf-8').write(p.stdout+p.stderr)
    s='FAIL=0' in p.stdout+p.stderr
    return t,p.returncode,s,open(f).read().strip() if os.path.exists(f) else 'exact'
with ThreadPoolExecutor(6) as ex: res=list(ex.map(go,J))
with open(f'{O}/sweep.csv','w') as h:
    h.write('mode,D,E,XI,trunc,reseed,n_wrong,n_out,rmse,maxabs,mean\n')
    for t,c,s,l in res:
        print(t,'rc',c,'pass0fail',s,l); 
        if l!='exact': h.write(l+'\n')
