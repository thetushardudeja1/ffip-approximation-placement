"""C1 extension: does FFIP's running-recurrence restructuring make pre-adder
approximation STRUCTURALLY WORSE than in plain FIP?

FIP recomputes a[m,k]+b[k,n] fresh for every output column n. An approximate
adder there injects a fixed-magnitude, column-independent error (this is what
`preadd_err` in ffip.py/c1_analytical.py models -- a read-time snapshot).

FFIP instead keeps a running recurrence g[n] = g[n-1] + y[n] so consecutive
columns reuse prior additions. If the recurrence's ADDER itself is the
approximate component (not a value read out of it), each step's error becomes
part of the state and is carried into every subsequent step -- errors from
column 1 are still present, uncorrected, at column N-1.

------------------------------------------------------------------------------
Derivation
------------------------------------------------------------------------------
Inject an independent zero-mean error eps_j (Var = s2) at each recurrence
step j = 1..n. Because the recurrence is a running sum, the accumulated error
in g at column n is the SUM of all step errors so far:

    g[n] = g_exact[n] + E[n],   E[n] = eps_1 + ... + eps_n,   Var(E[n]) = n * s2

This is standard random-walk accumulation, and it applies independently to
both operand channels (g1, g2) of a pair. At column n, the product error
has the SAME multiplicative form as the pre-adder derivation (c1_analytical.py
section 1) but with s2 replaced by n*s2 (the accumulated variance so far):

    Var(pair error @ column n) = 2 * (n*s2) * E[p^2] + (n*s2)^2

Summed over P = K/2 independent pairs:

    Var_recurrence(n) = P * ( 2*n*s2*E[p^2] + (n*s2)^2 )

Compare to the FIP-equivalent snapshot injection (c1_analytical.predict,
site='preadder'), which is Var_preadd = P*(2*s2*E[p^2] + s2^2) at EVERY
column -- flat, no n-dependence. So Var_recurrence(n) / Var_preadd -> n for
large enough n*s2 relative to s2 (dominant term ratio n). This predicts
output error GROWS across the systolic array's column dimension under
FFIP's restructuring, purely from where in the pipeline the approximate
adder sits -- a genuinely FFIP-specific (not just "pre-adder") risk.

Usage: python code/golden_model/c1_recurrence.py
"""
import numpy as np

from ffip import DTYPE, classic_matmul, ffip_matmul
from error_injection import make_bounded_error
from c1_analytical import injection_var, operand_ms


def predict_recurrence_std(n: int, K: int, max_err: int, prob: float, lo=-16, hi=16) -> float:
    """Predicted output-error STD at column n (0-indexed). Column 0 is the
    recurrence's untouched initial state (0 steps -> 0 error); column n>=1
    has had exactly n recurrence steps applied (ffip.py's loop runs
    `for n in range(1, N)`, producing column n from column n-1 in its n-th
    iteration), so accumulated variance at column n is n * s2."""
    s2 = injection_var(max_err, prob)
    pairs = K // 2
    ep2 = operand_ms(lo, hi)
    acc_var = n * s2   # accumulated recurrence-error variance at this column
    var = pairs * (2.0 * acc_var * ep2 + acc_var * acc_var)
    return float(np.sqrt(var))


def measure_recurrence_per_column(M, N, K, max_err, prob, trials, seed, lo=-16, hi=16):
    """Return array of shape (N,): empirical output-error STD at each column,
    using the recur_err hook (error injected inside the running recurrence,
    compounding across columns) vs. classic_matmul reference."""
    rng = np.random.default_rng(seed)
    per_col_errs = [[] for _ in range(N)]
    for _ in range(trials):
        a = rng.integers(lo, hi, size=(M, K)).astype(DTYPE)
        b = rng.integers(lo, hi, size=(K, N)).astype(DTYPE)
        c_ref = classic_matmul(a, b)
        recur_err = make_bounded_error(max_err, prob, rng)
        c, _, _, _ = ffip_matmul(a, b, recur_err=recur_err)
        err = (c.astype(np.float64) - c_ref.astype(np.float64))   # (M, N)
        for n in range(N):
            per_col_errs[n].append(err[:, n].ravel())
    return np.array([np.std(np.concatenate(col)) for col in per_col_errs])


def measure_snapshot_per_column(M, N, K, max_err, prob, trials, seed, lo=-16, hi=16):
    """Same, but using the FIP-equivalent read-time preadd_err snapshot
    (fixed magnitude, no compounding) as the n=0 baseline for comparison."""
    rng = np.random.default_rng(seed)
    per_col_errs = [[] for _ in range(N)]
    for _ in range(trials):
        a = rng.integers(lo, hi, size=(M, K)).astype(DTYPE)
        b = rng.integers(lo, hi, size=(K, N)).astype(DTYPE)
        c_ref = classic_matmul(a, b)
        preadd_err = make_bounded_error(max_err, prob, rng)
        c, _, _, _ = ffip_matmul(a, b, preadd_err=preadd_err)
        err = (c.astype(np.float64) - c_ref.astype(np.float64))
        for n in range(N):
            per_col_errs[n].append(err[:, n].ravel())
    return np.array([np.std(np.concatenate(col)) for col in per_col_errs])


def main(trials=300, seed=0):
    M, K = 8, 8
    N = 8
    max_err, prob = 2, 0.5

    emp_recur = measure_recurrence_per_column(M, N, K, max_err, prob, trials, seed)
    emp_snap = measure_snapshot_per_column(M, N, K, max_err, prob, trials, seed)
    pred_recur = np.array([predict_recurrence_std(n, K, max_err, prob) for n in range(N)])

    print(f"FFIP recurrence-error compounding vs. FIP-equivalent snapshot injection "
          f"(M={M}, K={K}, N={N}, max_err={max_err}, prob={prob}, {trials} trials)\n")
    hdr = f"{'col n':>6}{'pred_recur_std':>16}{'emp_recur_std':>16}{'ratio':>8}{'emp_snapshot_std':>18}"
    print(hdr)
    print("-" * len(hdr))
    for n in range(N):
        ratio = emp_recur[n] / pred_recur[n] if pred_recur[n] else float("nan")
        print(f"{n:>6}{pred_recur[n]:>16.3f}{emp_recur[n]:>16.3f}{ratio:>8.3f}{emp_snap[n]:>18.3f}")

    growth = emp_recur[-1] / emp_recur[1]
    flat = emp_snap[-1] / emp_snap[0]
    print(f"\nRecurrence-injection error grows {growth:.2f}x from column 1 (first step taken) "
          f"to column {N-1} (column 0 has 0 accumulated steps, so is excluded as the baseline).")
    print(f"Snapshot (FIP-equivalent) injection error changes {flat:.2f}x over the same span "
          f"(expected ~1x, i.e. flat).")
    print("\nFinding: approximating the adder INSIDE FFIP's running recurrence is structurally "
          "worse than approximating a pre-adder read out fresh each column (FIP) or than FFIP's "
          "own read-time snapshot -- error compounds across the column dimension. This is a "
          "genuinely FFIP-specific placement risk, distinct from the general pre-adder-vs-"
          "correction/accumulator asymmetry.")


if __name__ == "__main__":
    main()
