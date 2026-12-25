"""Writes docs/FULL_RESULTS.md from the logged files in results/ and figures/data/.

Run from anywhere:  python docs/make_tables.py
"""
import csv
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
rd = lambda p: list(csv.DictReader(open(ROOT / p, encoding='utf-8-sig')))
OUT = []
say = lambda *a: OUT.extend([*a, ''])
num = lambda v: f'{float(v):,.0f}'
pct = lambda a, b: f'{100 * (float(a) / float(b) - 1):+.1f} %'
big = lambda v: f'{float(v):,.0f}' if abs(float(v)) >= 1000 else f'{float(v):.1f}'


PLACE = {'preadder': 'D (before the multiplier)', 'correction': 'E (alpha and beta)', 'xi': 'XI (alpha only)', 'accumulator': 'Output'}


def table(head, rows, left=1):
    OUT.append('| ' + ' | '.join(head) + ' |')
    OUT.append('|' + '|'.join('---' if i < left else '---:' for i in range(len(head))) + '|')
    for r in rows:
        OUT.append('| ' + ' | '.join(str(x) for x in r) + ' |')
    OUT.append('')


NET = rd('results/network/summary.csv')
STAT = {r['run']: r for r in rd('results/network/paired_stats.csv')}
RTL = rd('results/rtl/sweep.csv')
AREA = {r['point']: r for f in ('matrix_ff_16x16', 'fixes_16x16', 'point_b_ff_16x16') for r in rd(f'results/synth/{f}.csv')}
GATE = {r['design']: r for r in rd('results/synth/gate_level_power.csv')}
FMAX = {r['point']: r for r in rd('results/synth/fmax_16x16.csv')}
SIZE = {r['point']: r for r in rd('results/synth/freerunning_4.0ns.csv')}

say('# All logged results', 'This file is written by `docs/make_tables.py` from the files in `results/` and `figures/data/`. Do not edit it by hand.',
    'For an explanation of each figure read [RESULTS.md](RESULTS.md). The terms are explained in [FAQ.md](FAQ.md#terms).')
say('1. [Error model](#1-error-model)', )
OUT.pop()
say('2. [RTL simulation](#2-rtl-simulation)\n3. [Neural networks](#3-neural-networks)\n4. [Synthesis and power](#4-synthesis-and-power)\n5. [Place and route](#5-place-and-route)')

# ---------------------------------------------------------------- 1
say('## 1. Error model')
say('### 1.1 Random errors: predicted and measured standard deviation', 'Each row is the mean of five seeds with 400 trials. "Size" is the largest injected error and "Prob." its probability.')
A = rd('figures/data/analytical_validation.csv')
rows = []
for c in dict.fromkeys((r['K'], r['amplitude'], r['probability']) for r in A):
    q = {s: [r for r in A if r['site'] == s and (r['K'], r['amplitude'], r['probability']) == c] for s in dict.fromkeys(r['site'] for r in A)}
    for s, v in q.items():
        p, m = float(v[0]['predicted_std']), mean(float(r['measured_std']) for r in v)
        rows.append([PLACE[s], *c, f'{p:.2f}', f'{m:.2f}', f'{100 * (m / p - 1):+.2f} %'])
table(['Injection point', 'K', 'Size', 'Prob.', 'Predicted', 'Measured', 'Difference'], rows)
say('### 1.2 Real lower-part OR adder at site D', '`M=4, K=8`, 400 columns. R = 0 means a fresh sum in every column (FIP).')
table(['Array', 'L', 'R', 'Mean, predicted', 'Mean, simulated', 'RMSE, predicted', 'RMSE, simulated', 'RMSE difference'],
      [[r['algebra'], r['L'], r['R'], f"{float(r['mean_pred']):.2f}", f"{float(r['mean_mc']):.2f}", big(r['rmse_pred']), big(r['rmse_mc']),
        f"{100 * (float(r['rmse_mc']) / float(r['rmse_pred']) - 1):+.2f} %"] for r in rd('results/model/loa_model.csv')])
say('### 1.3 Error kept in a register', 'Standard deviation at selected columns, mean of five seeds.')
Q = rd('figures/data/recurrence_validation.csv')
table(['Column', 'Kept in the register, measured', 'Kept in the register, predicted', 'Fresh sum in every column'],
      [[c] + [f"{mean(float(r[k]) for r in Q if int(r['column']) == c):.1f}" for k in ('recurrence_std', 'predicted_std', 'snapshot_std')] for c in (1, 2, 4, 8, 16, 32, 63)])
say('### 1.4 Karatsuba multiplication', 'The same random error at three places, mean of five seeds.')
KA = rd('figures/data/karatsuba_validation.csv')
table(['Injection point', 'RMSE'], [[{'preadder': 'Before the multiplier', 'correction': 'Middle term', 'accumulator': 'Output'}[s], f"{mean(float(r['rmse']) for r in KA if r['site'] == s):.1f}"] for s in dict.fromkeys(r['site'] for r in KA)])

# ---------------------------------------------------------------- 2
say('## 2. RTL simulation', '`M=4, K=8, N=400`, six seeds, 9600 outputs per row. The inputs are random integers from −64 to 63. R is the re-seeding interval of FFIP; "–" means no re-seeding.')
rows = []
for r in RTL:
    s, L = next(((k, r[k]) for k in ('D', 'E', 'XI') if int(r[k])), ('exact', 0))
    if s == 'exact':
        continue
    rows.append([('FIP', 'FFIP')[int(r['mode'])], s, L, r['reseed'] if int(r['reseed']) else '–', big(r['rmse']), big(r['mean']), num(r['maxabs']), f"{100 * int(r['n_wrong']) / int(r['n_out']):.1f} %"])
rows.sort(key=lambda r: (r[0] != 'FIP', 'D E XI'.split().index(r[1]), int(r[2]), 0 if r[3] == '–' else int(r[3])))
table(['Array', 'Site', 'L', 'R', 'RMSE', 'Mean error', 'Largest error', 'Outputs that differ'], rows, 2)

# ---------------------------------------------------------------- 3
say('## 3. Neural networks', 'Top-1 accuracy in percent on the 10,000 CIFAR-10 test images, unless another number is given. '
    '"Change" is in percentage points against the exact network, with a 95 % confidence interval for paired predictions. "p" is the McNemar test. '
    'The `.npz` file with the prediction for every image has the name in the last column.')
NAME = {'loa': 'LOA', 'trunc': 'truncation', 'passb': 'pass one input', 'marlin': 'MARLIN'}
SITE = {'MC': 'MARLIN in the classical array', 'MF': 'MARLIN in FIP'}


def runname(r):
    n = f"{r['arch']}_{r['site']}_{r['adder']}_L{r['L']}_R{r['R']}_n{r['images']}"
    return n + (f"_layer{r['layer']}" if r['layer'] else '')


def netrows(sel, cols):
    rows = []
    for r in sel:
        s = STAT.get(runname(r))
        rows.append(cols(r) + [r['top1_pct']] + ([f"{float(s['delta']):+.2f}", f"{float(s['ci_lo']):+.2f} to {float(s['ci_hi']):+.2f}", s['mcnemar_p']] if s else ['–'] * 3) + [f'`{runname(r)}`'])
    return rows


for i, (ar, nm) in enumerate((('resnet8', 'ResNet-8'), ('resnet20', 'ResNet-20')), 1):
    N = [r for r in NET if r['arch'] == ar and not r['layer']]
    ex = next(r for r in N if r['site'] == 'exact')
    say(f'### 3.{i} {nm}', f"Exact FIP: {ex['top1_pct']} % ({ex['correct']} of {ex['images']} images). Original network in PyTorch: {next(r for r in N if r['site'] == 'baseline')['top1_pct']} %." + (' The original network runs in 64-bit floating point. In the integer network the steps between the matrix products use 32 bits.' if ar == 'resnet20' else ''))
    key = lambda r: ('D E XI'.split().index(r['site']), list(NAME).index(r['adder']), int(r['L']))
    say('**FIP with approximate adders**')
    table(['Site', 'Adder', 'L', 'Top-1', 'Change', '95 % interval', 'p', 'File'],
          netrows(sorted((r for r in N if r['site'] in ('D', 'E', 'XI')), key=key), lambda r: [r['site'], NAME[r['adder']], r['L']]), 2)
    say('**FFIP with the LOA at D and re-seeding** (R = – means no re-seeding, 2000 images)')
    table(['L', 'R', 'Top-1', 'Change', '95 % interval', 'p', 'File'],
          netrows(sorted((r for r in N if r['site'] == 'FFIP'), key=lambda r: (int(r['L']), int(r['R']) or 999)), lambda r: [r['L'], r['R'] if r['R'] != '0' else '–']), 0)
    say('**MARLIN multipliers**')
    table(['Array', 'Level', 'Top-1', 'Change', '95 % interval', 'p', 'File'],
          netrows(sorted((r for r in N if r['adder'] == 'marlin'), key=lambda r: (r['site'], int(r['L']))), lambda r: [SITE[r['site']], r['L']]))
say('### 3.3 One approximate layer at a time', 'ResNet-20, LOA with `L=8` at D in one layer, first 2000 images. The exact network reaches '
    + next(r for r in NET if r['arch'] == 'resnet20' and r['site'] == 'exact')['top1_first2000_pct'] + ' % on these images.')
table(['Layer', 'Top-1', 'Change', '95 % interval', 'p', 'File'],
      netrows(sorted((r for r in NET if r['layer']), key=lambda r: int(r['layer'])), lambda r: [int(r['layer']) + 1]), 0)

# ---------------------------------------------------------------- 4
say('## 4. Synthesis and power', 'Cadence Genus, 28-nm FD-SOI, 0.85 V, 25 °C, high effort. All designs in this section meet their clock. "Total area" is cell area plus estimated wiring area.')
say('### 4.1 All 16×16 designs at 4 ns', 'Power in mW from three activity sources. "With delays" is the value used in the paper. Changes are against the classical array.')
D = [('Classical, exact', 'A_classic', 'A'), ('**FIP, exact**', 'FIP_exact', 'FIP'), ('FIP, D, L=2', 'FIP_D_L2', 'FIP_D2'), ('FIP, E, L=8', 'FIP_E_L8', 'FIP_E8'), ('FIP, E, L=10', None, 'FIP_E10'), ('FIP, XI, L=8', 'FIP_XI_L8', 'FIP_XI8'),
     ('**FFIP, exact**', 'FFIP_exact', 'FFIP'), ('FFIP, D, L=2', 'FFIP_D_L2', 'FFIP_D2'), ('FFIP, E, L=8', 'FFIP_E_L8', 'FFIP_E8'), ('FFIP, XI, L=8', 'FFIP_XI_L8', 'FFIP_XI8')]
D += [(f'Classical, MARLIN {l}', f'B_L{l}', f'B{l}') for l in (8, 26, 32, 47)] + [(f'FIP, MARLIN {l}', f'C_FIP_L{l}', f'C{l}') for l in (8, 26, 32, 47)]
a0, p0 = AREA['A_classic']['total_area_um2'], GATE['A']['with_delays_mW']
rows = []
for n, a, g in D:
    ar = AREA[a] if a else {'total_area_um2': FMAX['r26_E10']['total_area_um2']}
    t, q = ar['total_area_um2'], GATE[g]
    f = lambda k: num(ar[k]) if k in ar else '–'
    rows.append([n, f('cells'), f('cell_area_um2'), f('net_area_um2'), num(t), pct(t, a0)] + [f'{float(q[k]):.2f}' for k in ('default_activity_mW', 'zero_delay_mW', 'with_delays_mW')] + [pct(q['with_delays_mW'], p0)])
table(['Design', 'Cells', 'Cell area (µm²)', 'Wiring area (µm²)', 'Total area (µm²)', 'Area change', 'Default activity', 'No delays', 'With delays', 'Power change'], rows)
say('### 4.2 Area by type of cell')
table(['Exact array', 'Arithmetic (µm²)', 'Registers (µm²)', 'Other cells (µm²)', 'Wiring (µm²)', 'Total (µm²)', 'Flip-flops'],
      [[{'A': 'Classical'}.get(r['design'], r['design'])] + [num(r[k]) for k in ('arith', 'seq', 'other', 'net', 'total', 'flops')] for r in rd('results/synth/buckets.csv')])
say('### 4.3 Clock period', 'Total area in µm² of the exact 16×16 arrays.')
rows = []
for p in ('1p6', '2p0', '2p5', '3p0', '4p0', '5p0'):
    ns = float(p.replace('p', '.'))
    v = [float(AREA[{'A': 'A_classic', 'FIP': 'FIP_exact', 'FFIP': 'FFIP_exact'}[d]]['total_area_um2'] if p == '4p0' else FMAX[f'r26_fm{d}_{p}']['total_area_um2']) for d in ('A', 'FIP', 'FFIP')]
    rows.append([ns, f'{1000 / ns:.0f}'] + [num(x) for x in v] + [pct(v[1], v[0]), pct(v[2], v[0])])
table(['Period (ns)', 'Clock (MHz)', 'Classical', 'FIP', 'FFIP', 'FIP change', 'FFIP change'], rows, 0)
say('### 4.4 Array size', 'Total area in µm² at 4 ns.')
rows = []
for k, n in (('m3k8', '3×8'), ('m8k16', '8×16'), ('m16k16', '16×16')):
    v = [SIZE[f'{d}_{k}']['total_area_um2'] for d in ('A', 'FIP', 'FFIP')]
    rows.append([n] + [num(x) for x in v] + [pct(v[1], v[0]), pct(v[2], v[0])])
table(['M×K', 'Classical', 'FIP', 'FFIP', 'FIP change', 'FFIP change'], rows)
say('### 4.5 Shared alpha unit', 'FFIP, 3×8, 3 ns, earlier version of the arrays.')
S = {r['point']: r for r in rd('results/synth/alpha_shared_3.0ns.csv')}
table(['Alpha hardware', 'Total area (µm²)', 'Change'], [['One unit per row', num(S['C_perrow']['total_area_um2']), ''], ['One shared unit', num(S['C_shared']['total_area_um2']), pct(S['C_shared']['total_area_um2'], S['C_perrow']['total_area_um2'])]])

# ---------------------------------------------------------------- 5
say('## 5. Place and route', 'Cadence Innovus, exact 16×16 arrays, 4 ns. Power is from simulation with the extracted wire delays.')
Y = rd('results/synth/layout.csv')
table(['Array', 'Cell area (µm²)', 'Change', 'Wire length (mm)', 'Change', 'Power (mW)', 'Change'],
      [[{'A': 'Classical'}.get(r['design'], r['design']), num(r['cell_area_um2']), pct(r['cell_area_um2'], Y[0]['cell_area_um2']), num(r['wire_length_mm']), pct(r['wire_length_mm'], Y[0]['wire_length_mm']),
        f"{float(r['power_mW']):.2f}", pct(r['power_mW'], Y[0]['power_mW'])] for r in Y])

(ROOT / 'docs/FULL_RESULTS.md').write_text('\n'.join(OUT).rstrip() + '\n', encoding='utf-8', newline='\n')
print('docs/FULL_RESULTS.md', len(OUT), 'lines')
