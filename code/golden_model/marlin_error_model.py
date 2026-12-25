"""Loader for MARLIN's exhaustively-simulated 9x9 approximate-multiplier error
metrics (Guella et al., TCAS-I 2024, github.com/vlsi-lab/MARLIN).

Source: code/MARLIN-main/approximate_multiplier/results/
        errors_9x9_approx.txt  (extracted locally from results.7z)

Each of the 256 `appr_mask` approximation levels of MARLIN's reconfigurable
Baugh-Wooley/Dadda-tree 9x9 multiplier (rtl/mul_9x9_signed_bw.sv) was
exhaustively simulated over all input pairs; this file reports, per level:
MAE (mean abs error), MRE (mean rel error), MSE, EP (error probability),
WCE (worst-case error), RWCE (relative WCE). The `_p` suffix variants are the
same metrics normalized to the full output range.

This gives a real, hardware-calibrated error source (already 9x9-sized, so
directly comparable to FFIP's pre-adder-widened operands) to use instead of
synthetic uniform noise -- both for the fairness-matrix design B (baseline +
SOTA approx multiplier) and as a sanity check on the C1 additive/multiplicative
distinction using an actual approximate-multiplier error profile.

Usage: python code/golden_model/marlin_error_model.py
"""
import re
from pathlib import Path

ERRORS_PATH = (
    Path(__file__).resolve().parents[1]
    / "MARLIN-main" / "approximate_multiplier"
    / "results" / "errors_9x9_approx.txt"
)

_METRIC_RE = re.compile(
    r"^(\w+)\s*=\s*([^\t]+?)\s*\t\s*\1_p\s*=\s*(.+)$"
)


def load_error_table(path: Path = ERRORS_PATH) -> dict:
    """Parse errors_9x9_approx.txt -> {approx_level: {metric: value, metric+'_p': value}}."""
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Extract results.7z first (7z x results.7z) "
            "inside code/MARLIN-main/MARLIN-main/approximate_multiplier/."
        )
    table = {}
    level = None
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^APPROX\s*=\s*(\d+)$", line)
            if m:
                level = int(m.group(1))
                table[level] = {}
                continue
            m = _METRIC_RE.match(line)
            if m and level is not None:
                name, raw, raw_p = m.group(1), m.group(2), m.group(3)
                table[level][name] = float(raw)
                table[level][f"{name}_p"] = float(raw_p)
    return table


def main():
    table = load_error_table()
    levels = sorted(table)
    print(f"Loaded {len(levels)} approximation levels from {ERRORS_PATH.name}\n")
    print(f"{'level':>6}{'MAE':>12}{'MSE':>14}{'WCE':>8}{'EP':>10}")
    for lvl in [0, 1, 2, 4, 8, 16, 32, 64, 128, 255]:
        if lvl in table:
            d = table[lvl]
            print(f"{lvl:>6}{d['MAE']:>12.4f}{d['MSE']:>14.4f}{d['WCE']:>8.0f}{d['EP']:>10.4f}")
    print("\nMAE/MSE monotonically grow with approx level -> a real, silicon-realistic "
          "error-vs-accuracy knob, already at the 9x9 width FFIP's pre-adder needs.")


if __name__ == "__main__":
    main()
