"""Empirical validation of the C1 hypothesis: approximation error injected on
the FFIP pre-adder path is multiplicatively amplified by the opposing operand,
while error on the correction (alpha/beta) path or accumulator LSBs is only
additive.

Error model: each injection site gets an independent bounded integer error
term of matched PER-SITE magnitude (uniform in [-max_err, max_err]) and
PER-SITE hit probability `prob`. This matches per-operator approximation
(the actual unit of hardware reuse -- one approximate adder design instance,
applied everywhere it's used) but NOT total injected error volume: the three
sites have very different operator counts (pre-adder: M*N*K; correction:
M+N; accumulator: M*N), so aggregate injected error differs by orders of
magnitude across sites even at matched per-site (max_err, prob). That's
intentional -- it isolates the PROPAGATION mechanism (multiplicative vs.
additive) from the trivially confounding "more operators = more error" effect.

`xi`/`correction` distinction: per the architecture (weight-stationary array),
beta (eta, weight-side) is precomputed OFFLINE and exact for free; only alpha
(xi, activation-side) is computed at runtime and is the realistic runtime
approximation target. The `correction` site below perturbs both alpha and
beta (upper bound / worst case); `xi` perturbs alpha only (the realistic case).

Usage: python code/golden_model/error_injection.py
"""
import numpy as np

from ffip import DTYPE, classic_matmul, ffip_matmul


def make_bounded_error(max_err: int, prob: float, rng: np.random.Generator):
    """Return fn(arr) -> arr with a random subset of entries perturbed by an
    integer error uniform in [-max_err, max_err] (0 excluded so every hit is
    a real perturbation)."""
    if max_err <= 0 or prob <= 0:
        return lambda arr: arr

    def _err(arr: np.ndarray) -> np.ndarray:
        mask = rng.random(arr.shape) < prob
        mag = rng.integers(1, max_err + 1, size=arr.shape)
        sign = rng.choice([-1, 1], size=arr.shape)
        return (arr + mask * sign * mag).astype(DTYPE)

    return _err


def run_trial(M, N, K, max_err, prob, rng, site):
    """site in {'preadder', 'correction', 'xi', 'accumulator', 'none'}."""
    a = rng.integers(-16, 16, size=(M, K)).astype(DTYPE)
    b = rng.integers(-16, 16, size=(K, N)).astype(DTYPE)
    c_ref = classic_matmul(a, b)

    preadd_err = None
    correction_err = None
    if site == "preadder":
        preadd_err = make_bounded_error(max_err, prob, rng)
    elif site == "correction":
        base_err = make_bounded_error(max_err, prob, rng)
        correction_err = lambda alpha, beta: (base_err(alpha), base_err(beta))
    elif site == "xi":
        base_err = make_bounded_error(max_err, prob, rng)
        correction_err = lambda alpha, beta: (base_err(alpha), beta)

    c, _, _, _ = ffip_matmul(a, b, preadd_err=preadd_err, correction_err=correction_err)

    if site == "accumulator":
        accum_err = make_bounded_error(max_err, prob, rng)
        c = accum_err(c)

    err = (c.astype(np.float64) - c_ref.astype(np.float64)).ravel()
    return err


def summarize(errs: np.ndarray) -> dict:
    return {
        "mean_abs": float(np.mean(np.abs(errs))),
        "std": float(np.std(errs)),
        "max_abs": float(np.max(np.abs(errs))),
        "rmse": float(np.sqrt(np.mean(errs ** 2))),
    }


def main(trials=500, max_err=2, prob=0.5, seed=0):
    rng = np.random.default_rng(seed)
    sites = ["preadder", "correction", "xi", "accumulator"]
    results = {s: [] for s in sites}

    for _ in range(trials):
        M = rng.integers(2, 9)
        N = rng.integers(2, 9)
        K = rng.integers(2, 9)
        for s in sites:
            trial_rng = np.random.default_rng(rng.integers(0, 2**32 - 1))
            errs = run_trial(M, N, K, max_err, prob, trial_rng, s)
            results[s].append(errs)

    print(f"Error injection: max_err={max_err} (per-site uniform int magnitude), "
          f"prob={prob} (fraction of sites hit), {trials} random-shape trials\n")
    print(f"{'site':<12}{'mean|err|':>12}{'std':>12}{'rmse':>12}{'max|err|':>12}")
    for s in sites:
        errs = np.concatenate(results[s])
        stats = summarize(errs)
        print(f"{s:<12}{stats['mean_abs']:>12.3f}{stats['std']:>12.3f}"
              f"{stats['rmse']:>12.3f}{stats['max_abs']:>12.3f}")

    rmse = {s: summarize(np.concatenate(results[s]))["rmse"] for s in sites}
    print("\nC1 check: pre-adder error should be amplified (multiplicative) vs. "
          "correction/xi/accumulator error (additive) at matched per-site injection magnitude.")
    for s in ["correction", "xi", "accumulator"]:
        print(f"  pre-adder / {s} RMSE ratio = {rmse['preadder'] / rmse[s]:.2f}x")


if __name__ == "__main__":
    main()
