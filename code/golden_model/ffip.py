"""Golden-model reference implementations of classic, FIP, and FFIP matrix
multiplication (Pogue & Nicolici, IEEE Trans. Computers 2024).

Independent re-implementation (numpy, int64), derived from the public algebra
in https://github.com/trevorpogue/algebraic-nnhw (compiler/nnhw/arith/matmul.py),
kept dependency-free so it can be freely instrumented for error injection.

Naming: alpha = row-side correction term (from `a`, the activation matrix in a
weight-stationary array -> computed at runtime). beta = column-side correction
term (from `b`, the weight matrix -> precomputable offline when b is stationary).
"""
import numpy as np

DTYPE = np.int64


def _pad_even_k(a: np.ndarray, b: np.ndarray):
    """Pad the shared K dimension to even length with a zero row/column."""
    M, K = a.shape
    K2, N = b.shape
    assert K == K2
    if K % 2:
        a = np.concatenate([a, np.zeros((M, 1), dtype=DTYPE)], axis=1)
        b = np.concatenate([b, np.zeros((1, N), dtype=DTYPE)], axis=0)
    return a, b


def classic_matmul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a.astype(DTYPE) @ b.astype(DTYPE)).astype(DTYPE)


def get_alpha(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Row-side correction (per output row m), sums a[m,k]*a[m,k+1] over
    consecutive k pairs. Depends only on `a` (runtime term for weight-stationary)."""
    a, b = _pad_even_k(a, b)
    M, K = a.shape
    alpha = np.zeros(M, dtype=DTYPE)
    for k in range(0, K, 2):
        alpha += a[:, k] * a[:, k + 1]
    return alpha


def get_beta(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Column-side correction (per output column n), sums b[k,n]*b[k+1,n] over
    consecutive k pairs. Depends only on `b` (free/offline for weight-stationary)."""
    a, b = _pad_even_k(a, b)
    K, N = b.shape
    beta = np.zeros(N, dtype=DTYPE)
    for k in range(0, K, 2):
        beta += b[k, :] * b[k + 1, :]
    return beta


def fip_matmul(a: np.ndarray, b: np.ndarray, preadd_err=None, correction_err=None, mult_err=None):
    """Fast Inner Product: c[m,n] = sum_{k even} (a[m,k]+b[k+1,n])*(a[m,k+1]+b[k,n])
    - alpha[m] - beta[n]. Halves the multiplier count vs. classic matmul at the
    cost of pre-adders and the alpha/beta correction terms.

    preadd_err: optional fn(array_like_preadd) -> perturbed array, applied to
        p1/p2 before multiplication (models an approximate pre-adder).
    correction_err: optional fn(alpha, beta) -> (alpha, beta), applied to the
        correction terms before subtraction (models approximation on the
        xi/eta path).
    mult_err: optional fn(p1, p2) -> perturbed product, replacing the exact
        p1*p2 (models an approximate multiplier acting on exact pre-adder
        outputs, e.g. MARLIN's reconfigurable 9x9 multiplier).

    Returns (c, alpha, beta, preadd) where preadd holds every pre-adder sum
    actually computed on hardware (the amplification-risk operands for C1).
    """
    a, b = _pad_even_k(a, b)
    M, K = a.shape
    _, N = b.shape
    alpha = get_alpha(a, b)
    beta = get_beta(a, b)
    if correction_err is not None:
        alpha, beta = correction_err(alpha, beta)
    c = np.zeros((M, N), dtype=DTYPE)
    preadd = np.zeros((M, N, K), dtype=DTYPE)
    for k in range(0, K, 2):
        p1 = a[:, k][:, None] + b[k + 1, :][None, :]      # (M, N)
        p2 = a[:, k + 1][:, None] + b[k, :][None, :]       # (M, N)
        if preadd_err is not None:
            p1 = preadd_err(p1)
            p2 = preadd_err(p2)
        preadd[:, :, k] = p1
        preadd[:, :, k + 1] = p2
        c += mult_err(p1, p2) if mult_err is not None else p1 * p2
    c = c - alpha[:, None] - beta[None, :]
    return c, alpha, beta, preadd


def ffip_matmul(a: np.ndarray, b: np.ndarray, preadd_err=None, correction_err=None,
                 mult_err=None, recur_err=None):
    """Free-pipeline FIP: same result as FIP, but restructures the pre-adder
    chain into a running recurrence over n (g[m,n,k] = g[m,n-1,k] + y[k,n]) so
    consecutive output columns reuse prior additions instead of recomputing
    a[m,k]+b[k,n] from scratch, enabling free-running pipelined throughput.

    preadd_err: optional fn(array_like_g_slice) -> perturbed array, applied to
        a READ-ONLY COPY of each g[:, :, k] slice right before multiplication.
        Models a pre-adder error injected at read-out time; does NOT feed back
        into the recurrence, so it does not compound across columns (this is
        the FIP-equivalent injection point -- see recur_err for the
        FFIP-specific case).
    correction_err: optional fn(alpha, beta) -> (alpha, beta), as in fip_matmul.
    mult_err: optional fn(p1, p2) -> perturbed product, as in fip_matmul.
    recur_err: optional fn(array_like_g_step) -> perturbed array, applied
        INSIDE the recurrence to g[:, n, :] = recur_err(g[:, n-1, :] + y[:, n])
        at every step n=1..N-1. Because g[n] then feeds g[n+1], this error
        COMPOUNDS across columns (variance ~ n * s2 at column n), unlike
        preadd_err's fixed-magnitude read-time snapshot -- this is the
        mechanism unique to FFIP's running-recurrence restructuring of FIP.

    Returns (c, alpha, beta, g) where g holds every pre-adder recurrence value
    (the amplification-risk operands for C1).
    """
    a, b = _pad_even_k(a, b)
    M, K = a.shape
    _, N = b.shape
    y = np.zeros((K, N), dtype=DTYPE)
    y[:, 0] = b[:, 0]
    y[:, 1:] = b[:, 1:] - b[:, :-1]

    g = np.zeros((M, N, K), dtype=DTYPE)
    for k in range(0, K, 2):
        g[:, 0, k] = a[:, k + 1] + y[k, 0]
        g[:, 0, k + 1] = a[:, k] + y[k + 1, 0]
    for n in range(1, N):
        step = g[:, n - 1, :] + y[:, n][None, :]
        if recur_err is not None:
            step = recur_err(step)
        g[:, n, :] = step

    alpha = get_alpha(a, b)
    beta = get_beta(a, b)
    if correction_err is not None:
        alpha, beta = correction_err(alpha, beta)
    c = np.zeros((M, N), dtype=DTYPE)
    for k in range(0, K, 2):
        p1 = g[:, :, k]
        p2 = g[:, :, k + 1]
        if preadd_err is not None:
            p1 = preadd_err(p1)
            p2 = preadd_err(p2)
        c += mult_err(p1, p2) if mult_err is not None else p1 * p2
    c = c - alpha[:, None] - beta[None, :]
    return c, alpha, beta, g


def _self_test(trials=200, seed=0):
    rng = np.random.default_rng(seed)
    for t in range(trials):
        M = rng.integers(1, 9)
        N = rng.integers(1, 9)
        K = rng.integers(1, 9)
        a = rng.integers(-16, 16, size=(M, K)).astype(DTYPE)
        b = rng.integers(-16, 16, size=(K, N)).astype(DTYPE)

        c_ref = classic_matmul(a, b)
        c_fip, _, _, _ = fip_matmul(a, b)
        c_ffip, _, _, _ = ffip_matmul(a, b)

        assert np.array_equal(c_ref, c_fip), f"FIP mismatch trial {t}, shapes M={M} N={N} K={K}"
        assert np.array_equal(c_ref, c_ffip), f"FFIP mismatch trial {t}, shapes M={M} N={N} K={K}"
    print(f"OK: classic == FIP == FFIP (bit-exact) across {trials} random trials "
          f"(shapes up to 8x8x8, values in [-16,16))")


if __name__ == "__main__":
    _self_test()
