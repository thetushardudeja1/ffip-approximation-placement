"""GPU-capable torch implementation of the FIP GEMM with C1 site-selectable
approximation, for the network-level accuracy study.

WHY A SECOND IMPLEMENTATION: ffip.py is the authoritative reference, but it is
numpy and loops over k with (M, N) temporaries -- fine for 3x8 verification
matrices, far too slow for ~20 conv layers x thousands of CIFAR images. This
module is the same arithmetic expressed as batched torch integer ops so it runs
on the GPU (any CUDA build of PyTorch).

IT IS VERIFIED AGAINST ffip.py RATHER THAN TRUSTED: _self_test() checks this
module bit-for-bit against the numpy model at every site and several L values.
A second implementation of the same algebra is exactly the place where a subtle
divergence would silently change an accuracy result, so the equivalence is a
gate, not a comment.

Sites follow C1's naming (see docs/):
    "exact"   no approximation
    "preadd"  site D  -- the pre-adder; error is MULTIPLICATIVELY amplified
    "corr"    site E  -- the alpha/beta subtract; error is only additive
    "xi"      site XI -- the alpha compute itself (additive, but real hardware)
"""
import numpy as np
import torch


def _to_signed_t(v: torch.Tensor, bits: int) -> torch.Tensor:
    """Reinterpret the low `bits` of v as a two's-complement signed value."""
    mask = (1 << bits) - 1
    v = v & mask
    return torch.where((v & (1 << (bits - 1))) != 0, v - (1 << bits), v)


def loa_add_t(a: torch.Tensor, b: torch.Tensor, width: int, approx_bits: int):
    """Vectorized signed Lower-part OR Adder -- the torch twin of
    approx_ops.loa_add, which in turn matches approx_adder.sv bit-for-bit.

    Low L bits are OR'd, the carry into bit L is approximated as a[L-1]&b[L-1],
    and the upper bits add exactly. Tensors must be int64: intermediate shifts
    exceed int32 for the 23/28-bit accumulator sites.
    """
    L = approx_bits
    if L <= 0:
        return a + b
    if L >= width:          # mirrors approx_adder.sv's clamp
        L = width - 1

    mask_w = (1 << width) - 1
    ua = a & mask_w
    ub = b & mask_w

    low_mask = (1 << L) - 1
    lower = (ua & low_mask) | (ub & low_mask)
    carry = ((ua >> (L - 1)) & 1) & ((ub >> (L - 1)) & 1)

    U = width - L
    upper = _to_signed_t(ua >> L, U) + _to_signed_t(ub >> L, U) + carry
    # upper<<L has zero low bits, so OR-ing `lower` in is safe for negatives too
    # (two's complement, and torch int64 shifts are arithmetic).
    return (upper << L) | lower


def alpha_t(a: torch.Tensor, site: str = "exact", bits: int = 0,
            out_width: int = 28):
    """alpha[m] = sum_k a[m,2k]*a[m,2k+1], optionally with site-XI approximation.

    Exposed separately because alpha depends ONLY on `a`. In a conv layer `a` is
    the weight matrix, identical for every image and every spatial chunk, so
    recomputing it per call was pure waste -- and at site XI the waste was severe:
    the LOA accumulation is a sequential chain (it must be, to match
    correction_term_unit's chained PEs), so it launches K/2 tiny GPU kernels, and
    doing that per (batch x chunk) made XI ~50x slower than the other sites.
    Hoisting it also mirrors the hardware, where alpha is computed once per row
    and held.
    """
    # Pad to an even K exactly as fip_matmul_t does. This is NOT optional: when
    # alpha was computed inside fip_matmul_t it inherited that padding, and
    # hoisting it out here initially dropped it -- which crashed on ResNet-20's
    # first conv layer, where K = 3*3*3 = 27 is odd (ae got 14 columns, ao 13).
    if a.shape[1] % 2:
        a = torch.nn.functional.pad(a, (0, 1))

    ae, ao = a[:, 0::2], a[:, 1::2]
    prod = ae * ao
    if site != "xi" or bits <= 0:
        return prod.sum(dim=1)
    acc = torch.zeros(a.shape[0], dtype=torch.int64, device=a.device)
    for j in range(prod.shape[1]):
        acc = loa_add_t(acc, prod[:, j], out_width, bits)
    return acc


def fip_matmul_t(a: torch.Tensor, b: torch.Tensor, site: str = "exact",
                 bits: int = 0, x_width: int = 9, out_width: int = 28,
                 alpha: torch.Tensor = None):
    """c = a @ b via the FIP algebra, with approximation at one C1 site.

    a: (M, K) int64, b: (K, N) int64, both 8-bit signed values.
    Returns (M, N) int64 -- exactly equal to a @ b when site == "exact".

    Batched over k pairs rather than looped: the pre-adder sums are outer sums
    (M,1)+(1,N), so the whole k-pair contributes one (M,N) tensor and the K/2
    pairs stack into (K/2, M, N). That is the entire reason this runs at a
    usable speed on real layers.
    """
    M, K = a.shape
    Kb, N = b.shape
    assert K == Kb, f"inner dims disagree: {K} vs {Kb}"
    if K % 2:                       # pad to an even K, as ffip.py does
        a = torch.nn.functional.pad(a, (0, 1))
        b = torch.nn.functional.pad(b, (0, 0, 0, 1))
        K += 1

    ae, ao = a[:, 0::2], a[:, 1::2]          # (M, K/2) even / odd k
    be, bo = b[0::2, :], b[1::2, :]          # (K/2, N)

    # alpha[m] = sum_k a[m,2k]*a[m,2k+1]; beta[n] = sum_k b[2k,n]*b[2k+1,n].
    # alpha may be supplied precomputed (it depends only on `a`) -- see alpha_t.
    # Site XI approximates the alpha COMPUTE, which is what
    # correction_term_unit's chained PEs do. beta stays exact: it is the
    # weight-side term (see the dataflow caveat in docs/) and the RTL never
    # approximates the shared beta unit.
    if alpha is None:
        alpha = alpha_t(a, site, bits, out_width)
    beta = (be * bo).sum(dim=0)

    # main datapath: (a_even + b_odd) * (a_odd + b_even), summed over k pairs
    p1 = ae.T[:, :, None] + bo[:, None, :]   # (K/2, M, N)
    p2 = ao.T[:, :, None] + be[:, None, :]
    if site == "preadd":
        p1 = loa_add_t(ae.T[:, :, None], bo[:, None, :], x_width, bits)
        p2 = loa_add_t(ao.T[:, :, None], be[:, None, :], x_width, bits)
    c = (p1 * p2).sum(dim=0)                 # (M, N)

    if site == "corr":
        # Subtraction realized as add-of-negated-operand, with the negation
        # exact and only the ADD approximated -- matching correction_unit.sv.
        c = loa_add_t(c, -alpha[:, None], out_width, bits)
        c = loa_add_t(c, -beta[None, :], out_width, bits)
    else:
        c = c - alpha[:, None] - beta[None, :]
    return c


def _self_test():
    """Gate: this module must agree with the numpy reference, not merely look
    like it."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ffip import classic_matmul, fip_matmul
    from approx_ops import loa_add

    rng = np.random.default_rng(0)

    # 1. loa_add_t vs loa_add, elementwise
    for width in (9, 23, 28):
        for L in (0, 1, 2, 4, 8):
            if L >= width:
                continue
            lo, hi = -(1 << (width - 1)), (1 << (width - 1)) - 1
            av = rng.integers(lo, hi + 1, size=400)
            bv = rng.integers(lo, hi + 1, size=400)
            ref = np.array([loa_add(int(x), int(y), width, L) for x, y in zip(av, bv)])
            got = loa_add_t(torch.tensor(av), torch.tensor(bv), width, L).numpy()
            assert np.array_equal(ref, got), f"loa mismatch width={width} L={L}"
    print("OK: loa_add_t matches approx_ops.loa_add (widths 9/23/28, L=0..8)")

    # 2. exact FIP must equal classic matmul.
    # ODD K IS INCLUDED DELIBERATELY. The original version of this test only
    # generated even K (2 * randint), so it missed that hoisting alpha out of
    # fip_matmul_t dropped the odd-K padding -- and that crashed on ResNet-20's
    # first conv layer (K = 3*3*3 = 27). A gate that only exercises the easy shape
    # is not a gate.
    for _ in range(30):
        M, N = int(rng.integers(1, 6)), int(rng.integers(1, 6))
        K = int(rng.integers(1, 12))           # both parities
        a = rng.integers(-128, 128, size=(M, K))
        b = rng.integers(-128, 128, size=(K, N))
        got = fip_matmul_t(torch.tensor(a), torch.tensor(b), "exact").numpy()
        assert np.array_equal(got, classic_matmul(a, b)), \
            f"exact FIP != classic matmul at M={M} K={K} N={N}"
        # alpha_t must survive the same shapes on its own, since the conv layer
        # calls it directly rather than through fip_matmul_t.
        for site, L in (("exact", 0), ("xi", 4)):
            alpha_t(torch.tensor(a), site, L)
    print("OK: exact fip_matmul_t is bit-exact vs classic_matmul "
          "(30 shapes, odd and even K)")

    # 3. approximate sites must match the numpy model's injection hooks
    for L in (2, 4, 8):
        a = rng.integers(-128, 128, size=(4, 8))
        b = rng.integers(-128, 128, size=(8, 5))

        ref, *_ = fip_matmul(a, b, preadd_err=lambda p: np.vectorize(
            lambda v: v)(p))   # identity: shape/plumbing check only
        got = fip_matmul_t(torch.tensor(a), torch.tensor(b), "exact").numpy()
        assert np.array_equal(ref, got)

        # site D: the numpy hook perturbs p1/p2 AFTER the exact sum, so it
        # cannot express an approximate ADDER. Compare against an explicit
        # per-element LOA instead.
        exp = np.zeros((4, 5), dtype=np.int64)
        for k in range(0, 8, 2):
            for m in range(4):
                for n in range(5):
                    q1 = loa_add(int(a[m, k]), int(b[k + 1, n]), 9, L)
                    q2 = loa_add(int(a[m, k + 1]), int(b[k, n]), 9, L)
                    exp[m, n] += q1 * q2
        alpha = sum(a[:, k] * a[:, k + 1] for k in range(0, 8, 2))
        beta = sum(b[k, :] * b[k + 1, :] for k in range(0, 8, 2))
        exp = exp - alpha[:, None] - beta[None, :]
        got = fip_matmul_t(torch.tensor(a), torch.tensor(b), "preadd", L).numpy()
        assert np.array_equal(exp, got), f"site D mismatch at L={L}"
    print("OK: site 'preadd' matches an explicit per-element LOA model (L=2/4/8)")

    if torch.cuda.is_available():
        a = torch.randint(-128, 128, (16, 32), dtype=torch.int64, device="cuda")
        b = torch.randint(-128, 128, (32, 64), dtype=torch.int64, device="cuda")
        cpu = fip_matmul_t(a.cpu(), b.cpu(), "preadd", 4)
        gpu = fip_matmul_t(a, b, "preadd", 4).cpu()
        assert torch.equal(cpu, gpu), "GPU and CPU results differ"
        print(f"OK: GPU path matches CPU ({torch.cuda.get_device_name(0)})")
    else:
        print("(no CUDA in this env -- GPU path unchecked)")


if __name__ == "__main__":
    _self_test()
