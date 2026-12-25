"""How biased is the LOA, and is a constant offset the right fix?

Fix A was proposed as "compensate the pre-adder's bias". Before building it, the
bias has to be MEASURED, because the right fix depends on its magnitude:
  * a LARGE per-add bias  -> a constant offset cancels it (cheap, effective)
  * a TINY per-add bias   -> a constant offset cannot represent it in integer
                             hardware, and the real problem is INTEGRATION over
                             many columns, so the fix is to bound the integration
                             window (re-seeding) instead.

Analytically, for uniform random bits the LOA error is
    err = c * 2^L - (a_low & b_low),   c = a[L-1] & b[L-1]
    E[err] = 2^L * (1/4) - (1/4)(2^L - 1) = +1/4   LSB
i.e. the standard carry rule is very nearly UNBIASED. This script checks that,
and checks it again on the operand distribution the array actually sees.

Run: python code/golden_model/loa_bias.py
"""
import numpy as np

from approx_ops import loa_add

X_WIDTH = 9          # pre-adder output width (site D)


def measure(L, sampler, n=200000, width=X_WIDTH, label=""):
    rng = np.random.default_rng(0)
    a, b = sampler(rng, n)
    errs = np.array([loa_add(int(x), int(y), width, L) - (int(x) + int(y))
                     for x, y in zip(a, b)], dtype=np.float64)
    return dict(L=L, label=label, mean=errs.mean(), std=errs.std(),
                mx=errs.max(), mn=errs.min())


def uniform_bits(rng, n):
    """Uniform over the full signed width -- the analytical assumption."""
    lo, hi = -(1 << (X_WIDTH - 1)), (1 << (X_WIDTH - 1)) - 1
    return rng.integers(lo, hi + 1, n), rng.integers(lo, hi + 1, n)


def array_operands(rng, n):
    """What site D actually adds: an activation and a weight, each U[-64,64).
    The pre-adder computes a_lo + b_hi, so both operands are 8-bit values."""
    return rng.integers(-64, 64, n), rng.integers(-64, 64, n)


def main():
    print("LOA error = approx - exact, at the site-D width "
          f"({X_WIDTH} bits)\n")
    print(f"{'dist':<18} {'L':>3} {'mean':>9} {'std':>9} {'min':>7} {'max':>7}")
    print("-" * 58)
    for label, sampler in (("uniform 9-bit", uniform_bits),
                           ("array operands", array_operands)):
        for L in (2, 4, 6, 8):
            r = measure(L, sampler, label=label)
            print(f"{label:<18} {r['L']:>3} {r['mean']:>9.3f} {r['std']:>9.2f} "
                  f"{r['mn']:>7.0f} {r['mx']:>7.0f}")
        print()

    print("INTERPRETATION")
    print("  If |mean| is a small fraction of an LSB, a constant integer offset")
    print("  CANNOT cancel it per-add -- the fix is not bias compensation but")
    print("  bounding how many times the error is integrated (re-seeding), since")
    print("  FFIP's recurrence adds this error once per output column.")
    print("  Predicted drift in the recurrence register after N columns:")
    for L in (2, 4):
        r = measure(L, array_operands)
        for N in (100, 400):
            print(f"    L={L}, N={N}: drift ~= {r['mean'] * N:>8.1f} "
                  f"(register is only {X_WIDTH} bits, range "
                  f"+/-{1 << (X_WIDTH - 1)})")


if __name__ == "__main__":
    main()
