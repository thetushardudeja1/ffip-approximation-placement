"""C1 generalization test #2: does the pre-adder-vs-correction placement
asymmetry (validated for FFIP in error_injection.py / c1_analytical.py) also
hold for Karatsuba matrix multiplication (KMM)?

Motivation (see ../../C1_GENERALIZATION_MEMO.md): KMM (Pogue & Nicolici, IEEE TC
2025, arXiv 2501.08889) is a SECOND restructured-arithmetic matmul with the same
structural signature as FFIP -- a product of pre-sums plus subtracted corrections.
If C1's amplification asymmetry reproduces here on an independent algebra, the
"general placement law for restructured-arithmetic GEMM" framing is empirically
demonstrated, not just argued.

Algorithm (2-digit Karatsuba, elementwise digit split at base `BASE`):
    a = a1*BASE + a0,  b = b1*BASE + b0     (per element; Python divmod handles
                                             signed values: a1=a//BASE, a0=a-a1*BASE)
    C1 = A1 @ B1                            (corner matmul, high digits)
    C0 = A0 @ B0                            (corner matmul, low digits)
    As = A1 + A0,  Bs = B1 + B0            (PRE-ADDERS, elementwise digit sums)
    Cs = As @ Bs = (A1+A0) @ (B1+B0)       (PRODUCT OF PRE-SUMS  <-- amplification site)
    mid = Cs - C1 - C0                      (= A1@B0 + A0@B1, the Karatsuba saving)
    C = C1*BASE^2 + mid*BASE + C0           (positional combine)

Exactly one matmul (Cs) is a product of pre-summed operands, mirroring FFIP's
pre-adder feeding a multiplier. An approximation on As/Bs has its error scaled by
the opposing pre-sum inside Cs (multiplicative); an approximation on the `mid`
correction or the final accumulate enters linearly (additive). That is C1, on a
different algebra.

Injection sites (matched per-site magnitude, mirroring error_injection.py):
    preadder    -> perturb As and Bs before Cs = As @ Bs   (predict: multiplicative)
    correction  -> perturb mid = Cs - C1 - C0               (predict: additive)
    accumulator -> perturb final C                          (predict: additive)

Signed nonnegative-agnostic: values may be negative; Python floor-division digit
split keeps a = a1*BASE + a0 exact regardless of sign, so KMM stays bit-exact vs
classic matmul (self-test below).

Usage: python code/golden_model/karatsuba.py
"""
import numpy as np

from ffip import classic_matmul, DTYPE
from error_injection import make_bounded_error

BASE = 16   # digit base for the 2-digit split


def _split(x, base=BASE):
    x1 = x // base
    x0 = x - x1 * base           # in [0, base); a1*base + a0 == a exactly (incl. signed)
    return x1.astype(DTYPE), x0.astype(DTYPE)


def kmm_matmul(a, b, base=BASE, preadd_err=None, correction_err=None, accum_err=None):
    """2-digit Karatsuba matrix multiply, bit-exact vs classic matmul when no
    error hooks are supplied. Hooks take/return arrays (same convention as
    make_bounded_error)."""
    a = a.astype(DTYPE)
    b = b.astype(DTYPE)
    A1, A0 = _split(a, base)
    B1, B0 = _split(b, base)

    As = A1 + A0
    Bs = B1 + B0
    if preadd_err is not None:
        As = preadd_err(As)
        Bs = preadd_err(Bs)

    C1 = classic_matmul(A1, B1)
    C0 = classic_matmul(A0, B0)
    Cs = classic_matmul(As, Bs)

    mid = Cs - C1 - C0
    if correction_err is not None:
        mid = correction_err(mid)

    C = C1 * (base * base) + mid * base + C0
    if accum_err is not None:
        C = accum_err(C)
    return C.astype(DTYPE)


def _self_test(trials=200, seed=0, lo=-128, hi=128):
    rng = np.random.default_rng(seed)
    for t in range(trials):
        M = int(rng.integers(1, 9)); N = int(rng.integers(1, 9)); K = int(rng.integers(1, 9))
        a = rng.integers(lo, hi, size=(M, K)).astype(DTYPE)
        b = rng.integers(lo, hi, size=(K, N)).astype(DTYPE)
        assert np.array_equal(kmm_matmul(a, b), classic_matmul(a, b)), \
            f"KMM mismatch trial {t}, M={M} N={N} K={K}"
    print(f"OK: Karatsuba KMM == classic matmul (bit-exact) across {trials} random trials "
          f"(base={BASE}, values in [{lo},{hi}))")


def run_trial(M, N, K, max_err, prob, rng, site, lo=-128, hi=128):
    a = rng.integers(lo, hi, size=(M, K)).astype(DTYPE)
    b = rng.integers(lo, hi, size=(K, N)).astype(DTYPE)
    c_ref = classic_matmul(a, b)

    preadd_err = correction_err = accum_err = None
    if site == "preadder":
        preadd_err = make_bounded_error(max_err, prob, rng)
    elif site == "correction":
        correction_err = make_bounded_error(max_err, prob, rng)
    elif site == "accumulator":
        accum_err = make_bounded_error(max_err, prob, rng)

    c = kmm_matmul(a, b, preadd_err=preadd_err, correction_err=correction_err, accum_err=accum_err)
    return (c.astype(np.float64) - c_ref.astype(np.float64)).ravel()


def _rmse(errs):
    return float(np.sqrt(np.mean(errs ** 2)))


def main(trials=500, max_err=2, prob=0.5, seed=0):
    rng = np.random.default_rng(seed)
    sites = ["preadder", "correction", "accumulator"]
    results = {s: [] for s in sites}

    for _ in range(trials):
        M = int(rng.integers(2, 9)); N = int(rng.integers(2, 9)); K = int(rng.integers(2, 9))
        for s in sites:
            trial_rng = np.random.default_rng(int(rng.integers(0, 2**32 - 1)))
            results[s].append(run_trial(M, N, K, max_err, prob, trial_rng, s))

    print(f"Karatsuba (KMM) C1 check: max_err={max_err} (per-site uniform int magnitude), "
          f"prob={prob}, {trials} random-shape trials\n")
    print(f"{'site':<12}{'mean|err|':>12}{'std':>12}{'rmse':>12}{'max|err|':>12}")
    rmse = {}
    for s in sites:
        errs = np.concatenate(results[s])
        rmse[s] = _rmse(errs)
        print(f"{s:<12}{np.mean(np.abs(errs)):>12.3f}{np.std(errs):>12.3f}"
              f"{rmse[s]:>12.3f}{np.max(np.abs(errs)):>12.3f}")

    print("\nC1 (Karatsuba): pre-adder error should be multiplicatively amplified vs. the "
          "additive correction/accumulator sites, at matched per-site injection magnitude.")
    for s in ["correction", "accumulator"]:
        print(f"  pre-adder / {s} RMSE ratio = {rmse['preadder'] / rmse[s]:.2f}x")
    print("\nIf the pre-adder/correction ratio is >> 1 (as it is for FFIP), the C1 placement "
          "asymmetry is confirmed to generalize to a SECOND restructured algebra -> the "
          "'general law for restructured-arithmetic GEMM' framing is empirically supported.")


if __name__ == "__main__":
    _self_test()
    print()
    main()
