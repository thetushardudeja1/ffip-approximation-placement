"""Network accuracy with MARLIN 9x9 approximate multipliers (exact lookup tables),
in the classical array (site MC) and inside FIP (site MF).  alpha/beta products and
all additions stay exact, as in the synthesized designs.  Logs like nn_eval_full.py."""
import sys, numpy as np, torch, nn_eval_full as e
from marlin_lut import load_lut, make_lut_mult_error
from ffip import fip_matmul
T = {}
def table(L):
    if L not in T: T[L] = torch.tensor(load_lut(L), device='cuda').reshape(-1).int()
    return T[L]
base = e.gemm
def gemm(W, X, cfg):
    s = cfg['site']
    if s not in ('MC', 'MF'): return base(W, X, cfg)
    t = table(cfg['L']); B, K, N = X.shape
    if s == 'MF':
        if K % 2: W = e.F.pad(W, (0, 1)); X = e.F.pad(X, (0, 0, 0, 1)); K += 1
        W = W.int(); X = X.int(); a0, a1, b0, b1 = W[:, 0::2], W[:, 1::2], X[:, 0::2], X[:, 1::2]
        f = lambda k: ((((a0[None, :, k, None] + b1[:, None, k]) & 511) << 9) | ((a1[None, :, k, None] + b0[:, None, k]) & 511)); n = K // 2
    else:
        W = (W.int() & 511) << 9; X = X.int() & 511; f = lambda k: W[None, :, k, None] | X[:, None, k]; n = K
    out = torch.zeros(B, W.shape[0], N, dtype=torch.int32, device='cuda'); st = max(1, int(3e7 // out.numel()))
    for k in range(0, n, st): out += t[f(slice(k, k + st))].sum(2, dtype=torch.int32)
    out = out.long()
    if s == 'MF': out = out - (W[:, 0::2] * W[:, 1::2]).sum(1).long()[None, :, None] - (X[:, 0::2] * X[:, 1::2]).sum(1).long()[:, None]
    return out
e.gemm = gemm
def check():
    r = np.random.default_rng(0)
    for K in (8, 27):
        a = r.integers(-127, 128, (5, K)); b = r.integers(-127, 128, (K, 9)); W = torch.tensor(a, device='cuda'); X = torch.tensor(b, device='cuda')[None]
        for L in (0, 8, 26, 47):
            m = make_lut_mult_error(L)
            c = sum(m(np.repeat(a[:, k][:, None], 9, 1), np.repeat(b[k][None], 5, 0)) for k in range(K))
            assert np.array_equal(gemm(W, X, dict(site='MC', L=L))[0].cpu().numpy(), c)
            assert np.array_equal(gemm(W, X, dict(site='MF', L=L))[0].cpu().numpy(), fip_matmul(a, b, mult_err=m)[0])
            if L == 0: assert np.array_equal(c, a @ b)
    print('marlin selftest OK', flush=True)
if __name__ == '__main__':
    torch.backends.cudnn.allow_tf32 = torch.backends.cuda.matmul.allow_tf32 = False; check()
    x, y = e.data()
    for ar in ('resnet8', 'resnet20'):
        for L in (47, 26, 32, 8):
            for s in ('MF', 'MC'): e.run(ar, dict(site=s, L=L, R=0, adder='marlin'), x, y, 10000)
