"""Fairness-matrix point B error characterization: the CLASSIC (non-restructured)
array built from MARLIN's real 9x9 approximate multiplier.

Point B is the SOTA bar the Week-9 gate is decided against: "does approximating
the right place in the restructured algebra (E/XI) beat approximating the
multiplier in a conventional array (B)?" To ask that at iso-accuracy we first
need B's accuracy as a function of MARLIN's approximation level, measured on
EXACTLY the same problem the RTL sweep used, so the RMSE numbers are directly
comparable:

    M=3, K=8, N=6, seeds 1..6, a,b ~ U[-64, 64)  ->  108 outputs per point

(Those are `cocotb_sim/test_systolic_array.py`'s settings. Any deviation makes
the RMSE incomparable to the D/E/XI column of the Pareto table, which is the
whole point of computing it.)

Point B approximates the MULTIPLIER, so unlike sites D/E/XI there is no
"placement" question here -- there is only one multiplier per MAC. The error
comes straight from MARLIN's LUT (real, biased, input-dependent hardware
error), not from injected noise.

NOTE on operand width: the classic array multiplies RAW 8-bit operands, so both
inputs sit comfortably inside the 9-bit signed LUT domain. This is exactly the
honest-accounting point from the plan -- FFIP needs 9x9 multipliers because the
pre-adder widens its operands, while the classic baseline only needs 8x8. Using
MARLIN's 9x9 LUT here is therefore CONSERVATIVE on area for B (it gets a bigger
multiplier than it strictly needs) but correct on error.

Run:
    python code/golden_model/point_b_error.py
"""
import numpy as np

from ffip import DTYPE, classic_matmul
from marlin_lut import load_lut, make_lut_mult_error

M, K, N = 3, 8, 6
SEEDS = [1, 2, 3, 4, 5, 6]
OPERAND_LO, OPERAND_HI = -64, 64

# Levels extracted locally (see marlin_lut.py's docstring for the 7z command to
# pull more). Level 0 is MARLIN's exact configuration.
#
# The mid-range levels were chosen by first shortlisting on MARLIN's own
# published aggregate table (marlin_error_model.py, all 256 levels) and then
# extracting only the shortlisted LUTs -- the full set is ~468 MB, and the
# aggregate table is good enough to ORDER levels even though its absolute
# numbers use a different operand distribution than ours.
#
# NOTE the level index is a partial-product MASK, not a magnitude: level 33
# (0b00100001) gates the same column as 32 plus one more, so error is only
# roughly monotonic in the integer level. That is why the band is sampled rather
# than bisected.
LEVELS = [0, 1, 8, 9, 12, 15, 19, 22, 26, 29, 32, 33, 35, 40, 43, 47, 128, 255]

# RTL sweep reference points on the SAME 108 outputs, carried here so the
# iso-accuracy level can be read off without cross-referencing another file.
# (mean error included because it decides the bias question below.)
RTL_SITES = {
    "D pre-adder L=2 (FIP)":  {"rmse": 163.0,  "mean": None},
    "D pre-adder L=2 (FFIP)": {"rmse": 454.6,  "mean": None},
    "E corr-subtract L=8":    {"rmse": 102.8,  "mean": 1.94},
    "XI alpha-compute L=8":   {"rmse": 120.3,  "mean": None},
}


def classic_matmul_approx_mult(a, b, mult_fn):
    """Classic matmul with every product replaced by mult_fn(a_ik, b_kj).

    Deliberately a plain triple loop over k rather than a vectorized einsum:
    it mirrors what baseline_array.sv actually does (one multiplier per (m,k)
    pair, exact accumulation afterwards) and keeps the accumulator exact so the
    ONLY error source is the multiplier -- the same discipline the other sites
    are measured under.
    """
    m_, k_ = a.shape
    _, n_ = b.shape
    out = np.zeros((m_, n_), dtype=DTYPE)
    for kk in range(k_):
        # outer-product accumulation: every (m, n) pair gets its k-th product
        prod = mult_fn(
            np.repeat(a[:, kk][:, None], n_, axis=1),
            np.repeat(b[kk, :][None, :], m_, axis=0),
        )
        out += prod.astype(DTYPE)
    return out


def measure(level):
    mult_fn = make_lut_mult_error(level)
    errs = []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        a = rng.integers(OPERAND_LO, OPERAND_HI, size=(M, K)).astype(DTYPE)
        b = rng.integers(OPERAND_LO, OPERAND_HI, size=(K, N)).astype(DTYPE)
        ref = classic_matmul(a, b)
        got = classic_matmul_approx_mult(a, b, mult_fn)
        errs.append((got - ref).ravel())
    e = np.concatenate(errs).astype(np.float64)
    # RMSE^2 = mean^2 + std^2. Splitting them matters here: a constant mean is
    # removable by a single offset subtraction per dot product (essentially free
    # in hardware -- one adder on an already-existing correction path), whereas
    # std is irreducible. Quoting only RMSE would flatter or damn a design
    # depending on how biased its operator happens to be. See main()'s note.
    return {
        "n": e.size,
        "rmse": float(np.sqrt(np.mean(e ** 2))),
        "max_abs": int(np.max(np.abs(e))),
        "mean": float(np.mean(e)),
        "std": float(np.std(e)),
        "nonzero_frac": float(np.mean(e != 0)),
    }


def main():
    # Sanity gate first: level 0 must be bit-exact, otherwise every number
    # below is measured against a broken reference.
    lut0 = load_lut(0)
    v = np.arange(-256, 256)
    assert np.array_equal(lut0[np.mod(v, 512)[:, None], np.mod(v, 512)[None, :]],
                          v[:, None] * v[None, :]), "level 0 is not exact"
    print("gate: MARLIN level 0 LUT is bit-exact over the full 512x512 domain\n")

    print(f"Point B (classic array + MARLIN 9x9 approx mult), "
          f"M={M} K={K} N={N}, seeds={SEEDS}")
    print(f"{'level':>6} {'RMSE':>10} {'std':>10} {'mean err':>10} "
          f"{'max|err|':>9} {'err rate':>9} {'bias%MSE':>9}")
    print("-" * 72)
    rows = []
    for lv in LEVELS:
        r = measure(lv)
        rows.append((lv, r))
        bias_share = (r["mean"] ** 2 / r["rmse"] ** 2) if r["rmse"] > 0 else 0.0
        print(f"{lv:>6} {r['rmse']:>10.2f} {r['std']:>10.2f} {r['mean']:>10.2f} "
              f"{r['max_abs']:>9d} {r['nonzero_frac']:>8.1%} {bias_share:>8.0%}")

    print("\nRTL sites on the SAME 108 outputs (for reading off iso-accuracy):")
    for name, v in RTL_SITES.items():
        mean_s = f"{v['mean']:+.2f}" if v["mean"] is not None else "   n/a"
        print(f"  {name:<26} RMSE {v['rmse']:>7.1f}   mean {mean_s}")

    target = RTL_SITES["E corr-subtract L=8"]["rmse"]
    best_rmse = min(rows, key=lambda r: abs(r[1]["rmse"] - target))
    best_std = min(rows, key=lambda r: abs(r[1]["std"] - target))
    print(f"\niso-accuracy level vs E_L8 (RMSE {target}):")
    print(f"  matching on RMSE (bias left in) : level {best_rmse[0]} "
          f"(RMSE {best_rmse[1]['rmse']:.1f}, std {best_rmse[1]['std']:.1f})")
    print(f"  matching on STD  (bias removed) : level {best_std[0]} "
          f"(RMSE {best_std[1]['rmse']:.1f}, std {best_std[1]['std']:.1f})")

    print("""
⚠️ WHY TWO ANSWERS -- this is a real methodological fork, not a rounding detail.
MARLIN's error is heavily BIASED (see the bias%MSE column: at the mid levels a
large majority of the mean-squared error is a constant offset, because gating
partial products removes value in one direction only). Our LOA sites are nearly
unbiased by comparison (E_L8's mean is +1.94 against an RMSE of 102.8).

A reviewer will immediately point out that a constant offset is removable for
almost nothing -- in this architecture there is ALREADY a subtractor on the
correction path, so the offset folds into it at zero extra cost. If bias
correction is allowed, B must be compared on std, and B gets meaningfully more
accurate for free, which RAISES the bar the restructured design has to clear.

Both numbers are therefore reported, and the paper should state which comparison
it uses and why. Choosing the RMSE match silently would flatter our design.""")


if __name__ == "__main__":
    main()
