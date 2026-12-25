"""Logged network-level evaluation (replaces the transcribed 2000-image table).

Every configuration writes per-image predictions (npz) plus one CSV row, so each
number in the paper can be recomputed.  Batches of 25 in dataset order, as in
nn_accuracy.py: the fake-quantizer's activation scale is taken per batch.

Sites : D (FIP pre-adder), E (terminal), XI (alpha chain), FFIP (recurrent D,
        re-seeded every R columns; R=0 = never).   A = weights (stationary),
        B = activations (one stream per image, columns = output positions).
Adders: loa | trunc (low bits dropped) | passb (low sum = b, carry = a[L-1]).
"""
import argparse, csv, json, pickle, sys, time
from pathlib import Path
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from nn_accuracy import build_model, _int_and_scale
from approx_gemm_torch import loa_add_t, fip_matmul_t
OUT = HERE.parents[1] / 'results' / 'network'


def add(x, y, L, kind='loa'):
    """x+y+err, integer tensors of any width (error depends on low L bits only)."""
    if L <= 0: return x + y
    m = (1 << L) - 1; s = x + y
    if kind == 'loa':
        h = 1 << (L - 1)
        return s - ((x & m) & (y & m)) + ((x & h & y) << 1)
    if kind == 'trunc': return s - (x & m) - (y & m)
    if kind == 'passb': return s - (x & m) + ((x & (1 << (L - 1))) << 1)
    raise ValueError(kind)


def wrap9(v): return ((v + 256) & 511) - 256


def main_path(W, X, cfg):
    """sum_k p*q for site D / FFIP.  W (C,K), X (B,K,N) int16 -> (B,C,N) int32."""
    L, kind = min(cfg['L'], 8), cfg['adder']
    B, K, N = X.shape; C = W.shape[0]
    a0, a1 = W[:, 0::2], W[:, 1::2]; b0, b1 = X[:, 0::2], X[:, 1::2]
    if cfg['site'] == 'D':
        out = torch.zeros(B, C, N, dtype=torch.int32, device=X.device)
        step = max(1, int(6e7 // (B * C * N)))          # bounded memory
        for k in range(0, K // 2, step):
            s = slice(k, k + step)
            p = add(a0[None, :, s, None], b1[:, None, s], L, kind)
            q = add(a1[None, :, s, None], b0[:, None, s], L, kind)
            out += (p.to(torch.int32) * q).sum(2, dtype=torch.int32)
        return out
    # FFIP: independent segments of R columns, each seeded through the SAME adder
    R = cfg['R'] or N; S = -(-N // R)
    d0 = torch.zeros_like(b0); d1 = torch.zeros_like(b1)
    d0[..., 1:] = b0[..., 1:] - b0[..., :-1]; d1[..., 1:] = b1[..., 1:] - b1[..., :-1]
    d0[..., ::R] = b0[..., ::R]; d1[..., ::R] = b1[..., ::R]
    pad = S * R - N
    if pad: d0 = F.pad(d0, (0, pad)); d1 = F.pad(d1, (0, pad))
    d0 = d0.reshape(B, K // 2, S, R); d1 = d1.reshape(B, K // 2, S, R)
    p = a0[None, :, :, None]; q = a1[None, :, :, None]; o = []
    for r in range(R):
        p = wrap9(add(p, d1[:, None, :, :, r], L, kind)); q = wrap9(add(q, d0[:, None, :, :, r], L, kind))
        o.append((p.to(torch.int32) * q).sum(2, dtype=torch.int32))
    return torch.stack(o, -1).reshape(B, C, S * R)[..., :N]


def gemm(W, X, cfg):
    """W (C,K), X (B,K,N) int64 -> exact or approximate W@X."""
    if W.shape[1] % 2: W = F.pad(W, (0, 1)); X = F.pad(X, (0, 0, 0, 1))
    s, L, kind = cfg['site'], cfg['L'], cfg['adder']
    if s == 'exact':
        return torch.matmul(W.double(), X.double()).long()
    pr = W[:, 0::2] * W[:, 1::2]; al = pr.sum(1)[None, :, None]
    be = (X[:, 0::2] * X[:, 1::2]).sum(1)[:, None]
    if s in ('D', 'FFIP'):
        return main_path(W.short(), X.short(), cfg).long() - al - be
    y = torch.matmul(W.double(), X.double()).long()
    if s == 'E':
        return add(add(y + al + be, -al, L, kind), -be, L, kind)
    acc = torch.zeros(W.shape[0], dtype=torch.int64, device=W.device)      # XI
    for j in range(pr.shape[1]): acc = add(acc, pr[:, j], L, kind)
    return y + al - acc[None, :, None]


class Layer(nn.Module):
    def __init__(s, ref, cfg): super().__init__(); s.ref, s.cfg = ref, cfg
    def forward(s, x):
        r = s.ref; wq, sw = _int_and_scale(r.weight, 8); xq, sx = _int_and_scale(x, 8)
        if isinstance(r, nn.Conv2d):
            X = F.unfold(xq.float(), r.kernel_size, r.dilation, r.padding, r.stride).long()
            h = (x.shape[2] + 2 * r.padding[0] - r.kernel_size[0]) // r.stride[0] + 1
            y = gemm(wq.flatten(1), X, s.cfg).float() / (sw * sx); y = y.reshape(*y.shape[:2], h, -1)
            return y if r.bias is None else y + r.bias.reshape(1, -1, 1, 1)
        y = gemm(wq, xq[:, :, None], s.cfg)[..., 0].float() / (sw * sx)
        return y if r.bias is None else y + r.bias


def layers(m): return [(n, c) for n, c in m.named_modules() if isinstance(c, (nn.Conv2d, nn.Linear))]
def swapped(arch, cfg):
    net = build_model(arch).cuda()
    for i, (n, c) in enumerate(layers(net)):
        on = cfg.get('layer') is None or cfg['layer'] == i
        par = net.get_submodule(n.rpartition('.')[0]) if '.' in n else net
        setattr(par, n.rpartition('.')[2], Layer(c, cfg if on else dict(site='exact', L=0, adder='loa', R=0)))
    return net


def data():
    d = pickle.load(open(Path.home() / 'cifar_data/cifar-10-batches-py/test_batch', 'rb'), encoding='bytes')
    x = torch.tensor(d[b'data']).reshape(-1, 3, 32, 32).float() / 255
    m = torch.tensor([.4914, .4822, .4465])[:, None, None]; s = torch.tensor([.2470, .2435, .2616])[:, None, None]
    return ((x - m) / s).cuda(), torch.tensor(d[b'labels']).cuda()


def selftest():
    g = torch.Generator('cuda').manual_seed(0); ri = lambda *s: torch.randint(-128, 128, s, device='cuda', generator=g)
    for K in (8, 27):
        W, X = ri(5, K), ri(3, K, 12)
        X = X.clamp(-127); W = W.clamp(-127)
        assert torch.equal(gemm(W, X, dict(site='exact', L=0, adder='loa', R=0)), torch.matmul(W.double(), X.double()).long())
        for site, ref in (('D', 'preadd'), ('E', 'corr'), ('XI', 'xi')):
            for L in (2, 4, 8):
                y = gemm(W, X, dict(site=site, L=L, adder='loa', R=0))
                for b in range(3): assert torch.equal(y[b], fip_matmul_t(W, X[b], ref, L)), (site, L)
        for L in (2, 4, 8):                                     # FFIP: R=1 is FIP; else explicit loop
            assert torch.equal(gemm(W, X, dict(site='FFIP', L=L, adder='loa', R=1)), gemm(W, X, dict(site='D', L=L, adder='loa', R=0)))
        for R in (0, 5):
            assert torch.equal(gemm(W, X, dict(site='FFIP', L=0, adder='loa', R=R)), torch.matmul(W.double(), X.double()).long())
            W2 = F.pad(W, (0, K % 2)); x = F.pad(X[0], (0, 0, 0, K % 2)); y = torch.zeros(5, 12, dtype=torch.int64, device='cuda')
            for n in range(12):
                sd = n == 0 or (R and n % R == 0); d = x[:, n] if sd else x[:, n] - x[:, n - 1]
                if sd: p, q = W2[:, 0::2], W2[:, 1::2]
                p = wrap9(loa_add_t(p, d[None, 1::2].expand_as(p), 9, 3)); q = wrap9(loa_add_t(q, d[None, 0::2].expand_as(q), 9, 3))
                y[:, n] = (p * q).sum(1)
            y = y - (W2[:, 0::2] * W2[:, 1::2]).sum(1)[:, None] - (x[0::2] * x[1::2]).sum(0)[None]
            assert torch.equal(y, gemm(W, X, dict(site='FFIP', L=3, adder='loa', R=R))[0]), R
    print('selftest OK', flush=True)


@torch.no_grad()
def run(arch, cfg, x, y, n):
    tag = f"{arch}_{cfg['site']}_{cfg['adder']}_L{cfg['L']}_R{cfg['R']}_n{n}" + (f"_layer{cfg['layer']}" if cfg.get('layer') is not None else '')
    f = OUT / (tag + '.npz')
    if f.exists(): return
    t = time.time(); net = build_model(arch).cuda().double() if cfg['site'] == 'baseline' else swapped(arch, cfg)
    dt = torch.float64 if cfg['site'] == 'baseline' else torch.float32
    pr = torch.cat([net(x[i:i + 25].to(dt)).argmax(1) for i in range(0, n, 25)]); ok = pr == y[:n]
    np.savez_compressed(f, pred=pr.cpu().numpy().astype(np.uint8), label=y[:n].cpu().numpy().astype(np.uint8), cfg=json.dumps(cfg))
    row = [arch, cfg['site'], cfg['adder'], cfg['L'], cfg['R'], cfg.get('layer', ''), n, int(ok.sum()), f'{100*ok.float().mean():.2f}', f'{100*ok[:2000].float().mean():.2f}', f'{time.time()-t:.0f}']
    c = OUT / 'summary.csv'; new = not c.exists()
    with open(c, 'a', newline='') as h:
        w = csv.writer(h)
        if new: w.writerow('arch,site,adder,L,R,layer,images,correct,top1_pct,top1_first2000_pct,seconds'.split(','))
        w.writerow(row)
    print(*row, flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--stage', default='core'); a = ap.parse_args()
    torch.backends.cudnn.allow_tf32 = torch.backends.cuda.matmul.allow_tf32 = False
    OUT.mkdir(parents=True, exist_ok=True); selftest(); x, y = data()
    C = lambda site, L=0, R=0, adder='loa', **k: dict(site=site, L=L, R=R, adder=adder, **k)
    J = []
    if a.stage == 'core':
        for ar in ('resnet8', 'resnet20'):
            J += [(ar, C('baseline'), 10000), (ar, C('exact'), 10000)]
            J += [(ar, C('E', L), 10000) for L in (2, 4, 8, 10, 12, 14)] + [(ar, C('XI', L), 10000) for L in (2, 4, 6, 8, 10)]
            J += [(ar, C('D', L), 10000) for L in (8, 4, 2, 1, 3)]
    if a.stage == 'ext':
        for ar in ('resnet8', 'resnet20'):
            J += [(ar, C('E', L, adder=k), 10000) for k in ('trunc', 'passb') for L in (4, 8, 10)]
            J += [(ar, C('D', L, adder=k), 10000) for k in ('trunc', 'passb') for L in (1, 2, 4)]
            J += [(ar, C('FFIP', L, R), 10000) for L in (1, 2) for R in (4, 16, 64)]
            J += [(ar, C('FFIP', 2, 0), 2000)]
        J += [('resnet20', C('D', 8, layer=i), 2000) for i in range(20)]
    for j in J: run(*j[:2], x, y, j[2])
