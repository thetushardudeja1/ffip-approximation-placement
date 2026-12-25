"""Error of one FFIP register over 400 columns with the LOA and no re-seeding.

20,000 random streams, operands uniform in [-64, 64). Writes ffip_drift.csv with
  mean, std     error of the stored sum if the register had unlimited width
  overflow_pct  share of streams in which the 9-bit register differs from that value
"""
import csv
from pathlib import Path
import numpy as np

T, N, COLUMNS = 20000, 400, (1, 2, 4, 16, 64, 100, 200, 300, 400)


def loa(a, b, L):
    m = (1 << L) - 1
    carry = (a >> (L - 1)) & (b >> (L - 1)) & 1
    return (((a >> L) + (b >> L) + carry) << L) | ((a | b) & m)


def wrap9(v):
    return ((v + 256) & 511) - 256


rng, rows = np.random.default_rng(0), []
for L in (2, 4, 6, 8):
    a, b = rng.integers(-64, 64, T), rng.integers(-64, 64, (N, T))
    reg, wide = a.copy(), a.copy()
    for n in range(N):
        y = b[n] - (b[n - 1] if n else 0)
        reg, wide = wrap9(loa(reg, y, L)), loa(wide, y, L)
        if n + 1 in COLUMNS:
            e = wide - (a + b[n])
            rows.append([L, n + 1, f'{e.mean():.2f}', f'{e.std():.2f}', f'{100 * (reg != wide).mean():.1f}'])
with open(Path(__file__).with_suffix('.csv'), 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['L', 'column', 'mean', 'std', 'overflow_pct'])
    w.writerows(rows)
for r in rows:
    print(*r)
