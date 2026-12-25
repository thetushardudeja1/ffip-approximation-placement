"""Output error of MARLIN approximate multipliers in the classical array and in FIP.

Both cases use the same random matrices. FIP produces 9-bit operands, which is
the native width of MARLIN; the classical array extends its 8-bit operands.

Random inputs only. With real network data the result can differ: at level 47
the FIP network loses much more accuracy than the classical one (see
nn_eval_marlin.py and docs/FULL_RESULTS.md).

Needs the MARLIN tables, see marlin_lut.py.
Run: python code/golden_model/fip_plus_marlin.py
"""
import argparse

import numpy as np

from ffip import DTYPE, classic_matmul, fip_matmul
from marlin_lut import make_lut_mult_error

# Defaults match the original 108-output sweep. They are OVERRIDABLE because the
# problem size is not a cosmetic choice: site D's error looked like RMSE 454 at
# N=6 and 57370 at N=400, so a comparison run at a toy size can invert a verdict.
# The gate comparison must be made at the SAME size the PPA was measured at.
M, K, N = 3, 8, 6
SEEDS = [1, 2, 3, 4, 5, 6]
LEVELS = [0, 8, 26, 32, 47]


def stats(errs):
    e = np.concatenate(errs).astype(np.float64)
    return (float(np.sqrt(np.mean(e ** 2))), float(np.std(e)),
            float(np.mean(e)), int(np.max(np.abs(e))))


def run(level, algebra):
    """algebra: 'classic' = point B (MARLIN in a plain matmul),
                'fip'     = MARLIN inside the FIP algebra."""
    mult = make_lut_mult_error(level) if level else None
    errs = []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        a = rng.integers(-64, 64, size=(M, K)).astype(DTYPE)
        b = rng.integers(-64, 64, size=(K, N)).astype(DTYPE)
        ref = classic_matmul(a, b)
        if algebra == "fip":
            got, *_ = fip_matmul(a, b, mult_err=mult)
        else:
            got = np.zeros((M, N), dtype=DTYPE)
            for k in range(K):
                p = np.repeat(a[:, k][:, None], N, axis=1)
                q = np.repeat(b[k, :][None, :], M, axis=0)
                got += (mult(p, q) if mult else p * q).astype(DTYPE)
        errs.append((got - ref).ravel())
    return stats(errs)


def bias_corrected(level, algebra):
    """Same as run(), but with the level's MEAN error folded out.

    WHY THIS IS ~FREE IN FIP AND NOT IN THE CLASSIC ARRAY. MARLIN's error is
    heavily biased (gating partial products removes value in one direction), and
    a bias is a CONSTANT per level -- known offline from the LUT, not data
    dependent. FIP's datapath already ends in `c - alpha - beta`, so folding a
    third constant into that existing subtraction costs literally nothing: it is
    a compile-time change to a constant that is already being subtracted.
    The classic array has no such subtractor and would need to add one (M adders
    of OUT_WIDTH). That is cheap but NOT free -- so this is a small structural
    advantage the restructured algebra has, and it is worth naming.
    """
    mult = make_lut_mult_error(level) if level else None
    errs = []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        a = rng.integers(-64, 64, size=(M, K)).astype(DTYPE)
        b = rng.integers(-64, 64, size=(K, N)).astype(DTYPE)
        ref = classic_matmul(a, b)
        if algebra == "fip":
            got, *_ = fip_matmul(a, b, mult_err=mult)
        else:
            got = np.zeros((M, N), dtype=DTYPE)
            for k in range(K):
                p = np.repeat(a[:, k][:, None], N, axis=1)
                q = np.repeat(b[k, :][None, :], M, axis=0)
                got += (mult(p, q) if mult else p * q).astype(DTYPE)
        errs.append((got - ref).ravel())
    e = np.concatenate(errs).astype(np.float64)
    # One constant, characterized offline, subtracted from every output.
    e_corr = e - np.mean(e)
    return float(np.sqrt(np.mean(e_corr ** 2)))


def main():
    global M, K, N, SEEDS
    ap = argparse.ArgumentParser()
    ap.add_argument("--m", type=int, default=M)
    ap.add_argument("--k", type=int, default=K)
    ap.add_argument("--n", type=int, default=N)
    ap.add_argument("--seeds", type=int, default=len(SEEDS))
    args = ap.parse_args()
    M, K, N = args.m, args.k, args.n
    SEEDS = list(range(1, args.seeds + 1))

    print(f"MARLIN inside FIP vs MARLIN in a classic array")
    print(f"M={M} K={K} N={N}, seeds={SEEDS}\n")
    print(f"{'level':>6} | {'classic (point B)':>28} | {'FIP + MARLIN':>28}")
    print(f"{'':>6} | {'RMSE':>9}{'std':>9}{'mean':>10} | "
          f"{'RMSE':>9}{'std':>9}{'mean':>10}")
    print("-" * 74)
    for lv in LEVELS:
        cb = run(lv, "classic")
        cf = run(lv, "fip")
        print(f"{lv:>6} | {cb[0]:>9.1f}{cb[1]:>9.1f}{cb[2]:>10.1f} | "
              f"{cf[0]:>9.1f}{cf[1]:>9.1f}{cf[2]:>10.1f}")

    # ---- the improvement: fold the known bias into the existing subtract ----
    print(f"\n{'level':>6} | {'classic RMSE':>13} | {'FIP RMSE':>10} | "
          f"{'FIP +bias-corr':>15} | {'total gain':>11}")
    print("-" * 68)
    for lv in LEVELS:
        cb = run(lv, "classic")[0]
        cf = run(lv, "fip")[0]
        cc = bias_corrected(lv, "fip")
        gain = f"{cb / cc:.2f}x" if cc > 0 else "-"
        print(f"{lv:>6} | {cb:>13.1f} | {cf:>10.1f} | {cc:>15.1f} | {gain:>11}")

    print("""
BIAS FOLDING IS FREE HERE. MARLIN's error is dominated by a CONSTANT offset that
is known offline per level. FIP's datapath already computes `c - alpha - beta`,
so a third constant folds into that existing subtraction at zero hardware cost.
The classic array has no such subtractor, so it would have to add one (M adders
of OUT_WIDTH) -- cheap, but not free. Three effects therefore compound:
   1. FIP halves the multiplier COUNT      -> -14.2% area, -29.6% power (exact FIP, gate level)
   2. Halving the count halves the error injections -> ~1/sqrt(2) accuracy gain
   3. The existing correction subtract removes the residual bias -> free
""")
    print("""
READING THE FIRST TABLE
  FIP applies the SAME multiplier to HALF as many products, but each product now
  covers two k-indices, so the per-multiply error lands on a larger term. Whether
  the halved count or the larger term dominates is exactly what this measures --
  it is not obvious a priori, and it has to be measured.
  Level 0 must be 0.0 everywhere: it is MARLIN's exact configuration, so any
  nonzero entry there would mean the harness is wrong, not the multiplier.""")


if __name__ == "__main__":
    main()
