"""Paired comparison of every run with the exact integer run: accuracy change, 95% CI (paired), exact McNemar p."""
import numpy as np, glob, os, re, csv, math
from scipy.stats import binomtest
D=os.path.dirname(os.path.abspath(__file__)); out=[]
def ok(f):
    z=np.load(f); return z['pred']==z['label']
for f in sorted(glob.glob(D+'/*.npz')):
    n=os.path.basename(f)[:-4]; arch=n.split('_')[0]; m=int(re.search(r'_n(\d+)',n)[1])
    e=ok(f'{D}/{arch}_exact_loa_L0_R0_n10000.npz')[:m]; c=ok(f)
    b,g=int((e&~c).sum()),int((~e&c).sum()); d=(g-b)/m*100
    se=math.sqrt(b+g-(b-g)**2/m)/m*100; p=binomtest(b,b+g,.5).pvalue if b+g else 1
    out.append([n,m,round(c.mean()*100,2),round(d,2),round(d-1.96*se,2),round(d+1.96*se,2),b,g,f'{p:.2g}']); print(*out[-1])
csv.writer(open(D+'/paired_stats.csv','w',newline='')).writerows([['run','images','top1','delta','ci_lo','ci_hi','lost','gained','mcnemar_p']]+out)
