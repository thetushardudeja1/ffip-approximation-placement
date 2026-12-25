"""Network-level accuracy of the C1 approximation sites, on a real quantized CNN.

WHY THIS MATTERS: every accuracy number in the project so far is RMSE on random
matrices. A reviewer will not accept that as "error resilience" -- the claim is
about DNN accelerators, so the evidence has to be DNN top-1 accuracy. This is the
last big evidence gap.

WHAT IT DOES: takes MARLIN's pretrained 8-bit quantized CIFAR-10 ResNet, replaces
every Conv2d/Linear with the FIP algebra from approx_gemm_torch.py, and injects
approximation at ONE C1 site at a time. The comparison is then apples-to-apples
with the RMSE study and the RTL sweep, because all three use the same operator
(LOA) at the same named sites.

    exact    no approximation                 -> must reproduce the FP baseline
    preadd   site D, C1's WRONG place         -> expected to collapse first
    corr     site E, correction subtract      -> expected to hold
    xi       site XI, alpha compute           -> expected to hold

RUN IT WITH A CUDA BUILD OF PYTORCH AND TORCHVISION:
    python code/golden_model/nn_accuracy.py --limit 1000

NOTE ON QUANTIZATION: MARLIN's quantize_tensor_function returns FAKE-quantized
floats -- clamp(round(s*x)) / s. Multiplying back by the scale recovers the exact
int8 tensor, which is what the hardware actually multiplies, so the integer GEMM
below operates on precisely the values the RTL would see.
"""
import argparse
import sys
import time
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from approx_gemm_torch import alpha_t, fip_matmul_t

MARLIN = Path(__file__).resolve().parents[1] / "MARLIN-main"


def _int_and_scale(t: torch.Tensor, bits: int = 8):
    """Recover (integer_tensor, scale) from a fake-quantized tensor."""
    max_v = 2 ** (bits - 1) - 1
    t_max = torch.max(torch.abs(t)).item()
    if t_max == 0.0:
        return torch.zeros_like(t, dtype=torch.int64), 1.0
    scale = max_v / t_max
    q = torch.clamp(torch.round(scale * t), -(max_v + 1), max_v)
    return q.to(torch.int64), scale


class ApproxConv2d(nn.Module):
    """Conv2d executed as an explicit integer GEMM through the FIP algebra."""

    def __init__(self, ref: nn.Conv2d, site: str, bits: int, chunk: int = 4096):
        super().__init__()
        self.ref = ref
        self.site = site
        self.bits = bits
        self.chunk = chunk

    def forward(self, x):
        w = self.ref.weight
        C_out = w.shape[0]
        wq, s_w = _int_and_scale(w, 8)
        xq, s_x = _int_and_scale(x, 8)

        W = wq.reshape(C_out, -1)                       # (C_out, K)
        # alpha depends only on the weights, so compute it ONCE for the layer
        # rather than per image and per spatial chunk (see alpha_t's docstring).
        alpha = alpha_t(W, self.site, self.bits)
        # im2col: (B, K, L) with L = H_out*W_out
        cols = F.unfold(xq.to(torch.float64), self.ref.kernel_size,
                        dilation=self.ref.dilation, padding=self.ref.padding,
                        stride=self.ref.stride).to(torch.int64)
        B, Kdim, Lspat = cols.shape

        outs = []
        for bi in range(B):
            col = cols[bi]                              # (K, L)
            # Chunk the spatial dim: the FIP kernel materializes a
            # (K/2, C_out, L) tensor, which is hundreds of MB at full L.
            pieces = []
            for s in range(0, Lspat, self.chunk):
                pieces.append(fip_matmul_t(W, col[:, s:s + self.chunk],
                                           self.site, self.bits, alpha=alpha))
            outs.append(torch.cat(pieces, dim=1))
        y = torch.stack(outs, 0).to(torch.float32) / (s_w * s_x)

        H_out = (x.shape[2] + 2 * self.ref.padding[0]
                 - self.ref.dilation[0] * (self.ref.kernel_size[0] - 1) - 1) \
            // self.ref.stride[0] + 1
        W_out = (x.shape[3] + 2 * self.ref.padding[1]
                 - self.ref.dilation[1] * (self.ref.kernel_size[1] - 1) - 1) \
            // self.ref.stride[1] + 1
        y = y.reshape(B, C_out, H_out, W_out)
        if self.ref.bias is not None:
            y = y + self.ref.bias.reshape(1, -1, 1, 1)
        return y


class ApproxLinear(nn.Module):
    def __init__(self, ref: nn.Linear, site: str, bits: int):
        super().__init__()
        self.ref, self.site, self.bits = ref, site, bits

    def forward(self, x):
        wq, s_w = _int_and_scale(self.ref.weight, 8)
        xq, s_x = _int_and_scale(x, 8)
        y = fip_matmul_t(wq, xq.T, self.site, self.bits).T
        y = y.to(torch.float32) / (s_w * s_x)
        if self.ref.bias is not None:
            y = y + self.ref.bias
        return y


def swap_layers(model, site, bits):
    """Replace every Conv2d/Linear in-place. Returns the count swapped."""
    n = 0
    for name, child in list(model.named_children()):
        if isinstance(child, nn.Conv2d):
            setattr(model, name, ApproxConv2d(child, site, bits))
            n += 1
        elif isinstance(child, nn.Linear):
            setattr(model, name, ApproxLinear(child, site, bits))
            n += 1
        else:
            n += swap_layers(child, site, bits)
    return n


def build_model(arch="resnet20"):
    sys.path.insert(0, str(MARLIN))
    from neural_networks.CIFAR10.resnet import resnet20, resnet8
    net = {"resnet20": resnet20, "resnet8": resnet8}[arch](mode="quant")
    ckpt = MARLIN / "neural_networks" / "models" / f"{arch}_quant_baseline_model.pth"
    sd = torch.load(ckpt, map_location="cpu", weights_only=False)
    net.load_state_dict(sd["model_state_dict"])
    net.eval()
    return net


def get_loader(data_root, batch, limit):
    from torchvision import datasets, transforms
    tf = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2470, 0.2435, 0.2616)),
    ])
    ds = datasets.CIFAR10(root=data_root, train=False, download=False, transform=tf)
    if limit:
        ds = torch.utils.data.Subset(ds, range(min(limit, len(ds))))
    return torch.utils.data.DataLoader(ds, batch_size=batch, shuffle=False)


@torch.no_grad()
def evaluate(net, loader, device):
    correct = total = 0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        pred = net(x).argmax(1)
        correct += (pred == y).sum().item()
        total += y.numel()
    return correct / total if total else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", default="resnet8", choices=["resnet8", "resnet20"])
    ap.add_argument("--data", default=str(Path.home() / "cifar_data"))
    ap.add_argument("--limit", type=int, default=500,
                    help="test images (full set is 10000; this is CPU/GPU time)")
    ap.add_argument("--batch", type=int, default=25)
    ap.add_argument("--sites", default="exact,corr,xi,preadd")
    ap.add_argument("--bits", default="2,4,8")
    args = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"device: {device}"
          + (f" ({torch.cuda.get_device_name(0)})" if device == "cuda" else ""))

    # ⚠️ TF32 OFF, or the BASELINE is the inaccurate one and every delta is
    # shifted. The unmodified model runs F.conv2d in float32; on an RTX 4060 with
    # TF32 enabled that accumulation loses precision, while our replacement does
    # exact int64 arithmetic. Measured directly:
    #     TF32=True   baseline=84.65%  exact_FIP=84.85%  delta=+0.20%
    #     TF32=False  baseline=84.85%  exact_FIP=84.85%  delta=+0.00%
    # So the exact FIP swap IS bit-faithful; the +0.20% was the reference being
    # wrong. With TF32 off, "exact" reproduces the baseline exactly, which is the
    # gate that makes every approximate row below attributable to approximation
    # rather than to plumbing.
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False

    loader = get_loader(args.data, args.batch, args.limit)

    # Reference: the quantized model with NO layer swapping, evaluated in
    # FLOAT64.
    #
    # WHY float64 AND NOT float32. Our replacement does exact int64 arithmetic,
    # so it is more precise than the unmodified model's F.conv2d. Measured on
    # ResNet-20 / 2000 images:
    #     baseline float32 : 91.70%
    #     baseline float64 : 91.60%
    #     exact FIP int64  : 91.60%   <- agrees with float64 exactly
    # and layer-level the two differ by rel 2.0e-07, i.e. float32 epsilon. Over
    # 20 layers with reductions up to K=576, that rounding flips 2 borderline
    # images -- which showed up as "exact = -0.10%" and would have made every
    # approximate row in the table look 0.10% better than it is. ResNet-8 was too
    # shallow for it to appear at all (there, exact matched float32 exactly).
    # Taking float64 as the reference makes `exact` reproduce it bit-for-bit,
    # which is the property that lets us attribute all remaining loss to
    # approximation.
    ref_net = build_model(args.arch).to(device).to(torch.float64)
    t0 = time.time()
    base = evaluate(ref_net,
                    [(x.to(torch.float64), y) for x, y in loader], device)
    print(f"\n{args.arch}, {args.limit} CIFAR-10 test images")
    print(f"baseline (MARLIN quantized, unmodified, float64): {base:.2%}  "
          f"[{time.time()-t0:.0f}s]")

    # ASCII only in printed output: when stdout is redirected to a file on
    # Windows it defaults to cp1252, and a 'delta' glyph here crashed a whole
    # ResNet-20 sweep with UnicodeEncodeError AFTER the baseline had already run.
    # Comments may use non-ASCII; printed text must not.
    print(f"\n{'site':<8} {'L':>3} {'top-1':>8} {'delta vs baseline':>18}")
    print("-" * 40)
    for site in args.sites.split(","):
        bit_list = [0] if site == "exact" else [int(b) for b in args.bits.split(",")]
        for L in bit_list:
            net = build_model(args.arch).to(device)
            swapped = swap_layers(net, site, L)
            t0 = time.time()
            acc = evaluate(net, loader, device)
            print(f"{site:<8} {L:>3} {acc:>7.2%} {acc-base:>+14.2%}   "
                  f"({swapped} layers, {time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
