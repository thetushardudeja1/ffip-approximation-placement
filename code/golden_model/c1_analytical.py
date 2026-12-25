"""C1 analytical error model for approximation inside FFIP algebra, with
empirical validation against the error-injection experiment.

------------------------------------------------------------------------------
Derivation
------------------------------------------------------------------------------
FFIP computes, per output (m, n):

    c = sum_{pairs} p1 * p2  -  alpha[m]  -  beta[n]

where each pair's pre-adder operands are p1 = a+b', p2 = a'+b (sums of two
input values). Inject an independent zero-mean error `eps` at a site.

1) PRE-ADDER path.  p1 -> p1 + e1,  p2 -> p2 + e2.  The perturbed product is

       (p1+e1)(p2+e2) = p1*p2  +  e1*p2 + e2*p1 + e1*e2
                                  \___________________/
                                   error on this pair

   The error is scaled by the OPPOSING operand (e1 by p2, e2 by p1) -> the
   amplification is multiplicative. With e independent of the operands and of
   each other, and Var(e) = s2:

       Var(pair error) = E[e1^2] E[p2^2] + E[e2^2] E[p1^2] + Var(e1 e2)
                       = 2 * s2 * E[p^2]  +  s2^2

   Summed over P independent pairs:

       Var_preadd = P * ( 2 * s2 * E[p^2] + s2^2 )

   The E[p^2] factor -- the mean-square operand magnitude -- is the amplifier.

2) CORRECTION path.  alpha -> alpha + da, beta -> beta + db.  c subtracts them,
   so the output error is -(da + db): purely ADDITIVE, no operand scaling.

       Var_correction = 2 * s2

   'xi' variant: per the weight-stationary architecture, beta (eta, weight
   side) is precomputed OFFLINE and exact for free; only alpha (xi,
   activation side) is a realistic runtime approximation target. Perturbing
   alpha alone:

       Var_xi = s2

3) ACCUMULATOR path.  c -> c + dc.  Output error = dc: purely ADDITIVE.

       Var_accum = s2

Amplification ratios (the headline C1 asymmetry), for s2 << E[p^2]:

       preadd/accum      ~ sqrt( 2 * P * E[p^2] )
       preadd/correction ~ sqrt( P * E[p^2] )

4) MULTIPLIER path (real hardware calibration, EXACT per-input-pair LUT, not
   a Gaussian proxy).  Instead of approximating the pre-adder INPUTS feeding
   an exact multiply, approximate the multiply ITSELF: p1*p2 -> lut(p1, p2),
   the actual output of a real approximate multiplier (MARLIN's reconfigurable
   9x9 Baugh-Wooley/Dadda-tree design, github.com/vlsi-lab/MARLIN, TCAS-I
   2024). MARLIN ships an exhaustive per-input-pair LUT for every one of its
   256 approximation levels (marlin_lut.py); this is the real, generally
   BIASED and input-dependent error function e(p1,p2) = lut(p1,p2) - p1*p2,
   not an idealized zero-mean noise source.

   e attaches to the product (not an operand), so it is NOT scaled by the
   opposing operand -- no multiplicative blowup. But being biased, its mean
   accumulates COHERENTLY (not just its variance) over P independent pairs:

       E[output error]   = P * mu_e             (mu_e = E[e] over the operand
                                                   distribution actually seen)
       Var[output error] = P * var_e             (var_e = Var[e], same dist.)

   mu_e, var_e are computed by Monte-Carlo averaging the exact LUT over the
   SAME pre-adder operand distribution used elsewhere in this file (sums of
   two uniform-int[lo,hi) values) -- NOT MARLIN's own reported MAE/MSE, which
   are exhaustive over the full uniform 9-bit range [-256,255) and can differ
   substantially from the error statistics actually seen by small-magnitude,
   near-zero-centered activations (the regime quantized NN activations live
   in). This distribution-dependence of approximate-multiplier error is a
   finding in its own right, not just a modeling nicety.

------------------------------------------------------------------------------
Injection-noise statistics
------------------------------------------------------------------------------
Each site is perturbed with probability `prob` (= rho); when hit, the magnitude
is a uniform integer in {1..A} (A = max_err) with a random sign. So

       s2 = Var(eps) = rho * E[mag^2] = rho * (A+1)(2A+1)/6

Input operands a, b are uniform integers on [lo, hi):

       n = hi-lo,  mu = (lo+hi-1)/2,  var_x = (n^2 - 1)/12
       E[p^2] = 2*var_x + (2*mu)^2      (p = a + b, independent)

Usage: python code/golden_model/c1_analytical.py
"""
import numpy as np

from ffip import DTYPE, classic_matmul, ffip_matmul
from error_injection import make_bounded_error, summarize
from marlin_error_model import load_error_table
from marlin_lut import load_lut, make_lut_mult_error


# ----------------------------------------------------------------------------
# Closed-form predictions
# ----------------------------------------------------------------------------
def injection_var(max_err: int, prob: float) -> float:
    """Var(eps) for the bounded-uniform-integer injection model."""
    e_mag2 = (max_err + 1) * (2 * max_err + 1) / 6.0     # E[mag^2], mag in 1..A
    return prob * e_mag2


def operand_ms(lo: int, hi: int) -> float:
    """E[p^2] for p = a + b, a,b iid uniform integers on [lo, hi)."""
    n = hi - lo
    mu = (lo + hi - 1) / 2.0
    var_x = (n * n - 1) / 12.0
    return 2.0 * var_x + (2.0 * mu) ** 2


def predict(site: str, K: int, max_err: int, prob: float, lo=-16, hi=16) -> float:
    """Predicted output-error STD for a given injection site and even K."""
    s2 = injection_var(max_err, prob)
    if site == "preadder":
        pairs = K // 2
        ep2 = operand_ms(lo, hi)
        var = pairs * (2.0 * s2 * ep2 + s2 * s2)
    elif site == "correction":
        var = 2.0 * s2
    elif site == "xi":
        var = s2
    elif site == "accumulator":
        var = s2
    else:
        raise ValueError(site)
    return float(np.sqrt(var))


def lut_error_stats(level: int, lo: int, hi: int, mc_samples=200_000, seed=1):
    """Monte-Carlo mean/variance of the real MARLIN multiplier's error
    e = lut(p1,p2) - p1*p2, for p1,p2 = sum of two iid uniform-int[lo,hi)
    operands (the actual FFIP pre-adder output distribution) -- NOT MARLIN's
    own full-uniform-9-bit-range statistics. Returns (mu_e, var_e)."""
    lut = load_lut(level)
    rng = np.random.default_rng(seed)
    p1 = rng.integers(lo, hi, size=mc_samples) + rng.integers(lo, hi, size=mc_samples)
    p2 = rng.integers(lo, hi, size=mc_samples) + rng.integers(lo, hi, size=mc_samples)
    idx1 = np.mod(p1, 512)
    idx2 = np.mod(p2, 512)
    approx = lut[idx1, idx2].astype(np.float64)
    exact = p1.astype(np.float64) * p2.astype(np.float64)
    e = approx - exact
    return float(np.mean(e)), float(np.var(e))


def predict_multiplier_lut(K: int, mu_e: float, var_e: float):
    """Predicted (mean, std) of output error when the multiplier itself is
    replaced by the real MARLIN LUT, given per-pair error mean/variance."""
    pairs = K // 2
    return pairs * mu_e, float(np.sqrt(pairs * var_e))


# ----------------------------------------------------------------------------
# Empirical measurement at fixed shape (so `pairs` is exact, no padding)
# ----------------------------------------------------------------------------
def measure(site: str, M, N, K, max_err, prob, trials, seed, lo=-16, hi=16):
    rng = np.random.default_rng(seed)
    errs = []
    for _ in range(trials):
        a = rng.integers(lo, hi, size=(M, K)).astype(DTYPE)
        b = rng.integers(lo, hi, size=(K, N)).astype(DTYPE)
        c_ref = classic_matmul(a, b)

        preadd_err = correction_err = None
        if site == "preadder":
            preadd_err = make_bounded_error(max_err, prob, rng)
        elif site == "correction":
            be = make_bounded_error(max_err, prob, rng)
            correction_err = lambda al, bt: (be(al), be(bt))
        elif site == "xi":
            be = make_bounded_error(max_err, prob, rng)
            correction_err = lambda al, bt: (be(al), bt)

        c, _, _, _ = ffip_matmul(a, b, preadd_err=preadd_err, correction_err=correction_err)

        if site == "accumulator":
            c = make_bounded_error(max_err, prob, rng)(c)

        errs.append((c.astype(np.float64) - c_ref.astype(np.float64)).ravel())
    return summarize(np.concatenate(errs))["std"]


def measure_multiplier(M, N, K, level, trials, seed, lo=-16, hi=16):
    """Measure (mean, std) of output error using the real MARLIN LUT at `level`."""
    rng = np.random.default_rng(seed)
    mult_err = make_lut_mult_error(level)
    errs = []
    for _ in range(trials):
        a = rng.integers(lo, hi, size=(M, K)).astype(DTYPE)
        b = rng.integers(lo, hi, size=(K, N)).astype(DTYPE)
        c_ref = classic_matmul(a, b)
        c, _, _, _ = ffip_matmul(a, b, mult_err=mult_err)
        errs.append((c.astype(np.float64) - c_ref.astype(np.float64)).ravel())
    errs = np.concatenate(errs)
    return float(np.mean(errs)), float(np.std(errs))


# ----------------------------------------------------------------------------
# Validation sweep
# ----------------------------------------------------------------------------
def main(trials=400, seed=0):
    M = N = 8
    configs = [
        # (K, max_err, prob)
        (4, 2, 0.5),
        (8, 2, 0.5),
        (8, 1, 1.0),
        (8, 4, 0.25),
        (6, 3, 0.5),
    ]
    sites = ["preadder", "correction", "xi", "accumulator"]

    print(f"C1 analytical vs empirical  (M=N={M}, {trials} trials/config)\n")
    hdr = f"{'K':>2} {'A':>2} {'rho':>4}  {'site':<11}{'pred_std':>10}{'emp_std':>10}{'ratio':>8}"
    print(hdr)
    print("-" * len(hdr))
    for (K, A, rho) in configs:
        for s in sites:
            pred = predict(s, K, A, rho)
            emp = measure(s, M, N, K, A, rho, trials, seed)
            ratio = emp / pred if pred else float("nan")
            print(f"{K:>2} {A:>2} {rho:>4}  {s:<11}{pred:>10.3f}{emp:>10.3f}{ratio:>8.3f}")
        # amplification asymmetry for this config
        pa = predict("preadder", K, A, rho)
        pc = predict("correction", K, A, rho)
        pac = predict("accumulator", K, A, rho)
        print(f"{'':>2} {'':>2} {'':>4}  -> predicted amp: preadd/corr={pa/pc:5.1f}x  "
              f"preadd/accum={pa/pac:5.1f}x\n")

    # -------------------------------------------------------------------
    # 4th site: real MARLIN 9x9 approximate-multiplier error, using the
    # EXACT per-input-pair LUT (not a Gaussian proxy) at a few approximation
    # levels, compared against a matched-magnitude preadder injection
    # (K=8, A=2, rho=0.5, same as one of the configs above). This model is
    # biased (mu_e != 0 in general), so we predict/measure mean AND std.
    # -------------------------------------------------------------------
    marlin_table = load_error_table()   # MARLIN's own full-uniform-9-bit stats, for comparison
    marlin_levels = [0, 1, 8, 32, 128, 255]
    K_ref = 8
    pa_std_ref = predict("preadder", K_ref, 2, 0.5)

    print("Real MARLIN 9x9 approx-multiplier error (exact LUT) as a 4th C1 site "
          f"(K={K_ref}, M=N={M}, {trials} trials/level)\n")
    hdr2 = (f"{'level':>6}{'mu_e':>9}{'pred_mu':>10}{'emp_mu':>10}"
            f"{'pred_std':>10}{'emp_std':>10}{'vs preadd':>11}{'global EP':>11}")
    print(hdr2)
    print("-" * len(hdr2))
    for lvl in marlin_levels:
        mu_e, var_e = lut_error_stats(lvl, lo=-16, hi=16)
        pred_mu, pred_std = predict_multiplier_lut(K_ref, mu_e, var_e)
        emp_mu, emp_std = measure_multiplier(M, N, K_ref, lvl, trials, seed)
        vs_preadd = pa_std_ref / emp_std if emp_std else float("inf")
        global_ep = marlin_table[lvl]["EP"]
        print(f"{lvl:>6}{mu_e:>9.3f}{pred_mu:>10.3f}{emp_mu:>10.3f}"
              f"{pred_std:>10.3f}{emp_std:>10.3f}{vs_preadd:>10.1f}x{global_ep:>11.4f}")

    print("\nBias-aware model: E[out err]=P*mu_e, Std[out err]=sqrt(P*var_e), both computed "
          "over the ACTUAL pre-adder operand distribution (small, near-zero-centered sums), "
          "not MARLIN's own full-uniform-9-bit-range MAE/MSE/EP. 'global EP' (error "
          "probability over the full 9-bit space) is shown alongside to make that gap visible: "
          "it need not match the error rate actually seen by small-magnitude activations.\n"
          "Even so, multiplier-error growth stays purely additive-in-P (mean AND variance) -- "
          "no E[p^2] amplification. Confirms: the multiplicative blowup is specific to "
          "approximating pre-adder INPUTS, not to 'approximating near the multiply'.")


if __name__ == "__main__":
    main()
