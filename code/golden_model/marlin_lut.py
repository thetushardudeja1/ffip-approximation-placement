"""Exact per-input-pair lookup tables for MARLIN's real 9x9 approximate
multiplier (Baugh-Wooley/Dadda-tree, github.com/vlsi-lab/MARLIN, TCAS-I 2024),
replacing the Gaussian-MSE proxy in c1_analytical.py with the actual
(biased, input-dependent) hardware function.

Source headers: code/MARLIN-main/neural_networks/adapt/
cpu-kernels-9x9/axx_mults_9x9/bw_mult_9_9_<level>.h -- extracted from
axx_mults_9x9.7z. The archive holds all 256 approximation levels
(~1.8MB uncompressed each, ~468MB total); only the levels actually needed
are extracted locally, e.g.:

    7z x code/MARLIN-main/neural_networks/adapt/cpu-kernels-9x9/axx_mults_9x9.7z \
        -ocode/MARLIN-main/neural_networks/adapt/cpu-kernels-9x9 \
        axx_mults_9x9/bw_mult_9_9_<level>.h

Format: `const int32_t lut [512][512] = {{...}, {...}, ...}`. Row/column
index r encodes a signed 9-bit value via two's-complement: v(r) = r if
r < 256 else r - 512 (same convention for columns). lut[r, c] holds that
level's approximate product of v(r) * v(c), from exhaustive simulation.
Parsed once per level, then cached as .npy (the raw headers are ~1.8MB of
text each; parsing is the dominant cost, not worth repeating).
"""
import re
from pathlib import Path

import numpy as np

RTL_LUT_DIR = (
    Path(__file__).resolve().parents[1]
    / "MARLIN-main" / "neural_networks" / "adapt"
    / "cpu-kernels-9x9" / "axx_mults_9x9"
)
CACHE_DIR = Path(__file__).resolve().parent / "_marlin_lut_cache"

_INT_RE = re.compile(rb"-?\d+")
_HEADER_TOKENS = 3   # "32" (from int32_t), then the two 512s in "[512][512]"


def _parse_header(path: Path) -> np.ndarray:
    data = path.read_bytes()
    nums = _INT_RE.findall(data)
    vals = np.array(nums[_HEADER_TOKENS:], dtype=np.int64)
    if vals.size != 512 * 512:
        raise ValueError(f"{path}: expected {512*512} data values, got {vals.size}")
    return vals.reshape(512, 512).astype(np.int32)


def load_lut(level: int) -> np.ndarray:
    """Return the (512, 512) exact approximate-product table for `level`,
    indexed as lut[v & 0x1FF, v2 & 0x1FF] (two's-complement wrap)."""
    CACHE_DIR.mkdir(exist_ok=True)
    cache_path = CACHE_DIR / f"bw_mult_9_9_{level}.npy"
    if cache_path.exists():
        return np.load(cache_path)
    src = RTL_LUT_DIR / f"bw_mult_9_9_{level}.h"
    if not src.exists():
        raise FileNotFoundError(
            f"{src} not found. Extract it first with 7z from "
            f"{RTL_LUT_DIR.parent / 'axx_mults_9x9.7z'} "
            f"(path inside archive: axx_mults_9x9/bw_mult_9_9_{level}.h)."
        )
    lut = _parse_header(src)
    np.save(cache_path, lut)
    return lut


def make_lut_mult_error(level: int):
    """Return fn(p1, p2) -> exact approximate product from MARLIN's real
    multiplier at `level`, looked up via two's-complement wrap indexing.
    p1, p2 must fit in the 9-bit signed range [-256, 255]."""
    lut = load_lut(level)

    def _err(p1: np.ndarray, p2: np.ndarray) -> np.ndarray:
        if np.any(p1 < -256) or np.any(p1 > 255) or np.any(p2 < -256) or np.any(p2 > 255):
            raise ValueError("operand out of 9-bit signed range [-256, 255]")
        idx1 = np.mod(p1, 512).astype(np.int64)
        idx2 = np.mod(p2, 512).astype(np.int64)
        return lut[idx1, idx2]

    return _err


def _self_test():
    lut0 = load_lut(0)   # level 0 = exact (no approximation)
    rng = np.random.default_rng(0)
    v1 = rng.integers(-256, 256, size=2000)
    v2 = rng.integers(-256, 256, size=2000)
    idx1 = np.mod(v1, 512)
    idx2 = np.mod(v2, 512)
    looked_up = lut0[idx1, idx2]
    exact = v1 * v2
    assert np.array_equal(looked_up, exact), "level-0 LUT should be bit-exact multiplication"
    print(f"OK: level-0 LUT bit-exact vs. real multiplication across {v1.size} random pairs "
          f"in [-256, 256).")


if __name__ == "__main__":
    _self_test()
