"""Result figures, 3.5 in wide, near-square boxed panels.
Reads ONLY logged data in results/ and figures/data/*_validation.csv (no transcribed values)."""
from pathlib import Path
import csv, re, numpy as np, matplotlib as mpl; mpl.use('Agg'); import matplotlib.pyplot as plt
R = Path(__file__).resolve().parents[1]; O = R/'figures/results'; O.mkdir(exist_ok=True); S = R/'results/synth'
K, B, RD, OR, GY = '#111111', '#1f77b4', '#d62728', '#ff7f0e', '#9a9a9a'
mpl.rcParams.update({'font.family':'Arial','font.weight':'bold','axes.labelweight':'bold','font.size':6.4,'axes.labelsize':6.8,'mathtext.fontset':'custom','mathtext.rm':'Arial:bold','mathtext.it':'Arial:italic:bold','mathtext.bf':'Arial:bold','pdf.fonttype':42,'xtick.direction':'in','ytick.direction':'in','xtick.top':True,'ytick.right':True,'axes.linewidth':.8,'xtick.major.size':2.4,'ytick.major.size':2.4,'xtick.minor.size':1.4,'ytick.minor.size':1.4,'xtick.major.width':.7,'ytick.major.width':.7,'xtick.major.pad':2,'ytick.major.pad':2,'axes.labelpad':1.5,'legend.frameon':False,'legend.fontsize':5.6,'legend.handlelength':1.7,'legend.handletextpad':.35,'legend.labelspacing':.15,'legend.borderaxespad':.25,'legend.columnspacing':.8,'lines.linewidth':1.0,'lines.markersize':3,'lines.markeredgewidth':.7})
W, PW, PH = 3.5, 1.30, 1.08
def grid(rows, top=0):
    """rows x 2 boxed panels, each PW x PH inches"""
    H = rows*(PH+.36)+.05+top; f = plt.figure(figsize=(W, H))
    a = [f.add_axes([x/W, (H-.05-top-PH-r*(PH+.36))/H, PW/W, PH/H]) for r in range(rows) for x in (.40, 2.15)]
    for i, z in enumerate(a): z.letter = z.text(.04, .955, f'({"abcdef"[i]})', transform=z.transAxes, fontsize=7.6, va='top', zorder=9)
    return f, a
def save(f, n): f.savefig(O/f'{n}.pdf'); f.savefig(O/f'{n}.png', dpi=300); plt.close(f)
def rd(p): return list(csv.DictReader(open(p, encoding='utf-8-sig')))
NET = [r for r in rd(R/'results/network/summary.csv')]
def acc(arch, site, L=None, R_=0, adder=None, n='10000', layer=''):
    q = [r for r in NET if r['arch']==arch and r['site']==site and r['images']==n and r['layer']==layer and int(r['R'])==R_ and (L is None or int(r['L'])==L) and (adder is None or r['adder']==adder)]
    return float(q[-1]['top1_pct']) if q else None
def gate():
    k = dict(stat='default_activity_mW', zero='zero_delay_mW', sdf='with_delays_mW')
    return {r['design']: {n: float(r[c]) for n, c in k.items() if r[c]} for r in rd(S/'gate_level_power.csv')}
def areas():
    a = {}
    for r in rd(S/'matrix_ff_16x16.csv'): a[{'A_classic':'A','FIP_exact':'FIP','FFIP_exact':'FFIP'}.get(r['point'], r['point'].replace('_L',''))] = r
    for r in rd(S/'fixes_16x16.csv'):
        if r['point'].startswith('C_'): a['C'+r['marlin_level']] = r
    for r in rd(S/'point_b_ff_16x16.csv'):
        if r['point'].startswith('B_'): a['B'+r['marlin_level']] = r
    return a
def model():
    f, ax = grid(2); D = R/'figures/data'; r = rd(D/'analytical_validation.csv')
    cf = list(dict.fromkeys((z['K'], z['amplitude'], z['probability']) for z in r)); a = ax[0]
    a.plot([.7,150],[.7,150], color=GY, lw=.9, zorder=0)
    for s, c, k, l, fc in (('preadder',RD,'o','D',RD),('correction',B,'^','E',B),('xi',OR,'D','XI','w'),('accumulator',K,'s','Output','w')):
        q = [[z for z in r if z['site']==s and (z['K'],z['amplitude'],z['probability'])==g] for g in cf]
        a.plot([float(z[0]['predicted_std']) for z in q], [np.mean([float(w['measured_std']) for w in z]) for z in q], k, color=c, mfc=fc, label=l)
        print('model err', s, '%.2f%%' % (100*max(abs(np.mean([float(w['measured_std']) for w in z])/float(z[0]['predicted_std'])-1) for z in q)))
    a.set(xscale='log', yscale='log', xlabel='Predicted STD', ylabel='Measured STD', xlim=(.7,150), ylim=(.7,150)); a.legend(loc='lower right')
    r = rd(D/'recurrence_validation.csv'); x = np.arange(64); g = lambda c: np.array([[float(z[c]) for z in r if z['seed']==str(s)] for s in range(5)]).mean(0); a = ax[1]
    a.plot(x, g('recurrence_std'), color=RD, marker='o', markevery=8, label='Kept in state'); a.plot(x, g('predicted_std'), '--', color=K, label='Predicted'); a.plot(x, g('snapshot_std'), color=B, marker='^', markevery=8, label='Fresh each column')
    a.set(xlabel='Column index', ylabel='Output error STD', xlim=(0,64), ylim=(0,520), xticks=[0,16,32,48,64]); a.legend(loc='upper left', bbox_to_anchor=(.16,1))
    r = [z for z in rd(R/'results/model/loa_model.csv') if z['algebra']=='FIP']; x = [int(z['L']) for z in r]; a = ax[2]; g = lambda c: [float(z[c]) for z in r]
    a.plot(x, g('rmse_pred'), color=RD, label='Exact moments'); a.plot(x, g('rmse_indep_model'), '--', color=GY, label='Independent error'); a.plot(x, g('rmse_mc'), 'o', color=K, mfc='w', label='Simulated LOA')
    a.set(yscale='log', xticks=x, xlabel='Approximated bits $L$', ylabel='Output RMSE', xlim=(1.3,8.7), ylim=(70,12000)); a.legend(loc='lower right')
    r = rd(D/'karatsuba_validation.csv'); a = ax[3]
    for j, (s, c) in enumerate((('preadder',RD),('correction',B),('accumulator',K))):
        m = np.mean([float(z['rmse']) for z in r if z['site']==s]); a.bar(j, m, .62, color=mpl.colors.to_rgba(c,.45), ec='k', lw=.6); a.text(j, m*1.2, f'{m:.1f}', ha='center', fontsize=5.8)
    a.set(yscale='log', xticks=range(3), xticklabels=['Pre-adder','Middle','Output'], ylabel='Output RMSE', ylim=(.5,9000), xlim=(-.55,2.55)); a.tick_params(axis='x', length=0); a.letter.set_x(.86)
    save(f, 'fig05_error_model')
def rtl():
    f, ax = grid(1); sw = rd(R/'results/rtl/sweep.csv'); md = rd(R/'results/model/loa_model.csv'); a = ax[0]
    for m, s, c, k, fc, ls, l in ((1,'D',K,'s',K,'-','D, FFIP'),(0,'D',RD,'o',RD,'-','D, FIP'),(0,'XI',OR,'D','w','--','XI'),(0,'E',B,'^',B,'-','E')):
        a.plot(*zip(*sorted((int(r[s]), float(r['rmse'])) for r in sw if int(r['mode'])==m and int(r[s])>0 and int(r['reseed'])==0)), ls, marker=k, color=c, mfc=fc, label=l)
    a.set(yscale='log', xticks=[2,4,6,8], xlim=(1.3,8.7), ylim=(1,2e7), xlabel='Approximated bits $L$', ylabel='Output RMSE'); a.set_yticks([1,1e2,1e4,1e6]); a.legend(ncol=2, loc='upper right'); a = ax[1]
    for L, c, k, fc in ((4,B,'^',B),(2,RD,'o',RD)):
        a.plot(*zip(*sorted((int(r['reseed']), float(r['rmse'])) for r in sw if int(r['mode'])==1 and int(r['D'])==L and int(r['reseed'])>0)), marker=k, color=c, label=f'RTL, $L$ = {L}')
        z = [r for r in md if r['algebra']=='FFIP' and int(r['L'])==L]; a.plot([int(r['R']) for r in z], [float(r['rmse_pred']) for r in z], 'x', color=K, ms=4, mew=.9, zorder=6, label='Model' if L==2 else None)
    a.set(xscale='log', yscale='log', xlim=(.75,85), ylim=(80,20000), xlabel='Re-seed interval $R$', ylabel='Output RMSE'); a.set_xticks([1,4,16,64]); a.set_xticklabels([1,4,16,64]); a.xaxis.set_minor_locator(mpl.ticker.NullLocator()); a.legend(loc='upper left', bbox_to_anchor=(.13,1)); save(f, 'fig06_rtl_error')
def net():
    f, ax = grid(1)
    for a, ar, t in zip(ax, ('resnet8','resnet20'), ('ResNet-8','ResNet-20')):
        a.axhline(acc(ar,'exact',0), color=GY, lw=.9, zorder=0); a.axhline(10, color=GY, lw=.7, ls=':', zorder=0)
        for s, c, k, fc, ls in (('D',RD,'o',RD,'-'),('XI',OR,'D','w','--'),('E',B,'^',B,'-')):
            q = sorted({int(r['L']) for r in NET if r['arch']==ar and r['site']==s and r['adder']=='loa' and r['images']=='10000' and r['layer']==''})
            if q: a.plot(q, [acc(ar,s,L,adder='loa') for L in q], ls, marker=k, color=c, mfc=fc, label=s)
        a.set(xlabel='Approximated bits $L$', ylabel='Top-1 accuracy (%)', xticks=range(2,15,4), xlim=(0,15), ylim=(0,112)); a.set_yticks(range(0,101,25)); a.text(.96,.955,t,transform=a.transAxes,ha='right',va='top',fontsize=6.2)
    ax[0].legend(loc='lower left', bbox_to_anchor=(0,.1)); save(f, 'fig07_network_accuracy')
def layer():
    f, ax = grid(1); a = ax[0]
    for ar, c, k, l in (('resnet8',B,'^','ResNet-8'),('resnet20',RD,'o','ResNet-20')):
        for L, ls, fc in ((1,'-',c),(2,'--','w')):
            q = [(1, acc(ar,'D',L,adder='loa'))] + [(r, acc(ar,'FFIP',L,r,'loa')) for r in (4,16,64)]; q = [z for z in q if z[1] is not None]
            a.plot([z[0] for z in q], [z[1] for z in q], ls, marker=k, color=c, mfc=fc, label=f'{l}, $L$={L}')
    a.axhline(10, color=GY, lw=.7, ls=':', zorder=0); a.set(xscale='log', xlabel='Re-seed interval $R$', ylabel='Top-1 accuracy (%)', xlim=(.8,90), ylim=(0,125)); a.set_xticks([1,4,16,64]); a.set_xticklabels([1,4,16,64]); a.minorticks_off(); a.set_yticks(range(0,101,25)); a.legend(loc='upper right')
    e = [r for r in NET if r['arch']=='resnet20' and r['site']=='exact' and r['layer']==''][-1]; e = float(e['top1_first2000_pct'])
    q = {int(r['layer']): e-float(r['top1_pct']) for r in NET if r['arch']=='resnet20' and r['layer']!='' and r['images']=='2000'}; a = ax[1]; x = sorted(q)
    a.bar([i+1 for i in x], [q[i] for i in x], .7, color=mpl.colors.to_rgba(RD,.55), ec='k', lw=.5); a.axhline(0, color=GY, lw=.7)
    a.set(xlabel='Layer with approximate D', ylabel='Accuracy loss (points)', xlim=(0,21), xticks=[1,5,10,15,20]); y0, y1 = a.get_ylim(); a.set_ylim(min(y0,0), y1*1.2); save(f, 'fig08_site_D_in_networks'); return [('layer', len(x), q, 'exact2000', e)]
def hw():
    A, g = areas(), gate(); f, ax = grid(2); N = ['A','FIP','FFIP']; lab = ['Classical','FIP','FFIP']; x = np.arange(3); FC = dict(A=K, FIP=RD, FFIP=B)
    bk = {r['design']: r for r in rd(S/'buckets.csv')}; bot = np.zeros(3); a = ax[0]
    for k, c, l in (('arith',B,'Arithmetic'),('other','#c4c4c4','Other cells'),('seq',RD,'Registers'),('net','#ffffff','Wiring')):
        v = np.array([float(bk[n][k]) for n in N])/1e3; a.bar(x, v, .62, bottom=bot, color=mpl.colors.to_rgba(c,.6 if c in (B,RD) else 1), ec='k', lw=.6, label=l); bot += v
    for i in x: a.text(i, bot[i]+1.5, f'{bot[i]:.1f}', ha='center', fontsize=5.8)
    a.set(xticks=x, xticklabels=lab, ylabel=r'Area ($10^3$ $\mu$m$^2$)', ylim=(0,125), xlim=(-.55,2.55)); a.tick_params(axis='x', length=0); a.legend(ncol=2, loc='upper right', columnspacing=.5, handlelength=1.1, fontsize=5.3); a = ax[1]
    for j, (k, al, l) in enumerate((('stat',0.,'Default activity'),('zero',.3,'Gates, no delay'),('sdf',.85,'Gates, with delay'))):
        a.bar(x+(j-1)*.27, [g[n][k] for n in N], .25, color=mpl.colors.to_rgba(B,al), ec='k', lw=.6, label=l)
        if k=='sdf': [a.text(i+.27, g[n][k]+.6, f'{g[n][k]:.1f}', ha='center', fontsize=5.6) for i, n in enumerate(N)]
    a.set(xticks=x, xticklabels=lab, ylabel='Power (mW)', ylim=(0,48), xlim=(-.55,2.6)); a.tick_params(axis='x', length=0); a.legend(loc='upper right')
    fm = rd(S/'fmax_16x16.csv'); a = ax[2]
    for n, l, k in zip(N, lab, 'so^'):
        q = sorted([(4.0, float(A[n]['total_area_um2']), 'MET')] + [(float(r['period_ns']), float(r['total_area_um2']), r['verdict']) for r in fm if r['point'].startswith(f'r26_fm{n}_') and r['total_area_um2']!='NA'])
        ok = [z for z in q if z[2]=='MET']; no = [z for z in q if z[2]!='MET']
        a.plot([z[0] for z in ok], [z[1]/1e3 for z in ok], marker=k, color=FC[n], label=l); a.plot([z[0] for z in no], [z[1]/1e3 for z in no], k, mfc='w', color=FC[n])
    a.set(xlabel='Clock period (ns)', ylabel=r'Area ($10^3$ $\mu$m$^2$)'); y0, y1 = a.get_ylim(); a.set_ylim(y0, y0+(y1-y0)*1.4); a.legend(loc='upper right'); a = ax[3]
    sc = {r['point']: float(r['total_area_um2']) for r in rd(S/'freerunning_4.0ns.csv')}
    for n, l, k in zip(N[1:], lab[1:], 'o^'): a.plot(range(3), [100*(sc[f'{n}_{z}']/sc[f'A_{z}']-1) for z in ('m3k8','m8k16','m16k16')], marker=k, color=FC[n], label=l)
    a.axhline(0, color=GY, lw=.9, zorder=0); a.set(xticks=range(3), xticklabels=['3×8','8×16','16×16'], xlabel='Array size $M$ × $K$', ylabel='Area vs. classical (%)', xlim=(-.3,2.3), ylim=(-25,55)); a.legend(loc='upper right'); save(f, 'fig09_area_power')
def pareto():
    A, g = areas(), gate(); f, ax = grid(1, .2); out = []
    pts = [('A','exact',0,'loa','A'),('FIP','exact',0,'loa','FIP')] + [(f'B{l}','MC',l,'marlin','A') for l in (8,26,32,47)] + [(f'C{l}','MF',l,'marlin','FIP') for l in (8,26,32,47)] + [('FIP_D2','D',2,'loa','FIP'),('FIP_E8','E',8,'loa','FIP'),('FIP_XI8','XI',8,'loa','FIP')]
    st = {'A':('Classical, exact','s',K,K),'FIP':('FIP, exact','*',RD,RD),'B':('Classical, MARLIN','s',K,'w'),'C':('FIP, MARLIN','o',RD,'w'),'D':('FIP, LOA at D','x',B,B),'E':('FIP, LOA at E/XI','^',B,'w')}
    for a, ar, t in zip(ax, ('resnet8','resnet20'), ('ResNet-8','ResNet-20')):
        ref = acc(ar,'exact',0); seen = set(); a.axhspan(-1, 1, color='#eeeeee', zorder=0)
        for n, s, L, ad, fam in pts:
            y = acc(ar, s, L, adder=ad)
            if y is None or 'sdf' not in g.get(n, {}): print('missing', ar, n); continue
            k = n if n in ('A','FIP') else 'D' if '_D' in n else 'E' if '_' in n else n[0]; l, m, c, fc = st[k]; p = g[n]['sdf']; out.append((ar, n, round(p,2), y, round(ref-y,2)))
            a.plot(p, max(ref-y,0), m, color=c, mfc=fc, ms=6 if m=='*' else 3.4, label=None if l in seen else l, zorder=5 if m=='*' else 4); seen.add(l)
        a.set_yscale('symlog', linthresh=1); a.set(xlabel='Power (mW)', ylabel='Accuracy loss (points)', xlim=(18,31), ylim=(-.4,400)); a.set_yticks([0,1,10,100]); a.set_yticklabels([0,1,10,100]); a.set_xticks([20,24,28]); a.text(.96,.955,t,transform=a.transAxes,ha='right',va='top',fontsize=6.2)
    h, l = ax[0].get_legend_handles_labels(); f.legend(h, l, loc='upper center', ncol=3, fontsize=5.8, columnspacing=1.4); save(f, 'fig10_power_vs_accuracy'); return out
if __name__ == '__main__':
    import sys
    for n in sys.argv[1:] or ('model','rtl','net','layer','hw','pareto'):
        r = globals()[n]()
        if r: [print(*z) for z in r]
