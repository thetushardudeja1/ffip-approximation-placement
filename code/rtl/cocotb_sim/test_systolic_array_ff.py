"""cocotb test for systolic_array_ff.sv -- the FREE-RUNNING FIP/FFIP array.

Checks correctness AND retire rate. The retire-rate assertion is the point: this
variant exists only to remove a throughput mismatch, so a version that computed
correct results while stalling would pass a correctness-only test and quietly
reintroduce the very bug it was written to fix.

Also exercises the mode-dependent beta alignment (BETA_DELAY = 1 for FFIP, 0 for
FIP). A wrong alignment subtracts a neighbouring column's beta -- it breaks
nothing structurally, so only a full golden-model comparison catches it.
"""
import os
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotb.utils import get_sim_time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "golden_model"))
import numpy as np
from ffip import classic_matmul, DTYPE

M = int(os.environ.get("SA_M", "3"))
K = int(os.environ.get("SA_K", "8"))
N = int(os.environ.get("SA_N", "6"))
A_WIDTH = int(os.environ.get("SA_A_WIDTH", "8"))
X_WIDTH = int(os.environ.get("SA_X_WIDTH", "9"))
OUT_WIDTH = int(os.environ.get("SA_OUT_WIDTH", "28"))
MODE = int(os.environ.get("SA_MODE", "1"))
NUM_PE = K // 4
SEEDS = [int(s) for s in os.environ.get("SA_SEEDS", "1,2,3,4,5,6").split(",")]

# C1 approximation sites. At the exact point every output must match bit-for-bit;
# at an approximate point the DEVIATION is the measurement, so error statistics
# are reported instead of equality being asserted.
PREADD = int(os.environ.get("SA_PREADD_APPROX", "0"))   # site D
CORR = int(os.environ.get("SA_CORR_APPROX", "0"))       # site E
XI = int(os.environ.get("SA_XI_APPROX", "0"))           # site XI
# RECUR_TRUNC is an RTL PARAMETER, not a stimulus knob, so the test cannot infer
# it from the sites alone -- and getting that wrong makes the harness assert
# bit-exactness against an approximate build and report 9600 "failures" that are
# really the measurement. Mirrored into the environment by the runner.
TRUNC = int(os.environ.get("SA_RECUR_TRUNC", "0"))
EXACT = (PREADD == 0 and CORR == 0 and XI == 0 and TRUNC == 0)
RESULT_FILE = os.environ.get("SA_RESULT_FILE", "")

# RE-SEED INTERVAL. FFIP's pre-adder integrates its approximation error once per
# output column: the LOA's mean error is only +0.25 LSB (measured, and matching
# the analytical 2^L/4 - (2^L-1)/4 = 1/4), but integrated over N columns it
# becomes a ~0.25*N drift in a 9-bit register, which then gets multiplied by the
# opposing operand and eventually WRAPS. That is the whole mechanism behind
# RMSE 425 -> 57370 as N goes 6 -> 400.
#
# Re-seeding every R columns bounds that integration window. It needs NO RTL
# CHANGE: preadder.sv already selects `col0 ? a_hi : reg_lo` before the adder, so
# asserting col0 and supplying the ABSOLUTE weight (instead of the delta y) on
# that column recomputes the cross-sum exactly.
#   R = 1  -> re-seed every column: FIP's accuracy, FFIP's registers
#   R = 0  -> never re-seed after column 0: plain FFIP (unbounded drift)
#   1<R<N  -> drift bounded by ~0.25*R
SA_RESEED = int(os.environ.get("SA_RESEED_R", "0"))


def _pack(values, width):
    mask = (1 << width) - 1
    out = 0
    for i, v in enumerate(values):
        out |= (int(v) & mask) << (i * width)
    return out


def _to_signed(v, bits):
    v = int(v) & ((1 << bits) - 1)
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


async def _alpha_prologue(dut):
    """Fill the shared alpha store before streaming: NUM_PE pulses per row to
    fill the registered PE chain, then one load. Same reasoning as the
    stop-and-wait version -- loading before the chain fills latches a partial
    sum."""
    dut.en.value = 0            # hold the main pipeline while alpha is computed
    for m in range(M):
        dut.alpha_row.value = m
        dut.alpha_calc_en.value = 1
        for _ in range(NUM_PE):
            await RisingEdge(dut.clk)
        dut.alpha_calc_en.value = 0
        dut.alpha_calc_load.value = 1
        await RisingEdge(dut.clk)
        dut.alpha_calc_load.value = 0


@cocotb.test()
async def systolic_ff_matches_golden(dut):
    cocotb.start_soon(Clock(dut.clk, float(os.environ.get("SA_CLK_NS", "10")),
                            unit="ns").start())

    latency = (NUM_PE + 2 if MODE == 1 else NUM_PE + 1) + 1
    n_pass = n_fail = 0
    errs = []

    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        a = rng.integers(-64, 64, size=(M, K)).astype(DTYPE)
        b = rng.integers(-64, 64, size=(K, N)).astype(DTYPE)
        ref = classic_matmul(a, b)

        # Weight deltas, except on re-seed columns where the ABSOLUTE weight is
        # supplied so the pre-adder recomputes the cross-sum from scratch.
        y = np.zeros((K, N), dtype=DTYPE)
        reseed = [n == 0 or (SA_RESEED and n % SA_RESEED == 0) for n in range(N)]
        for n in range(N):
            y[:, n] = b[:, n] if reseed[n] else b[:, n] - b[:, n - 1]

        dut.resetn.value = 0
        dut.en.value = 0
        dut.col0.value = 0
        dut.a_rows.value = 0
        dut.b_row.value = 0
        dut.y_row.value = 0
        dut.alpha_row.value = 0
        dut.alpha_calc_en.value = 0
        dut.alpha_calc_load.value = 0
        for _ in range(3):
            await RisingEdge(dut.clk)
        dut.resetn.value = 1
        await RisingEdge(dut.clk)

        row_words = [_pack(a[m], A_WIDTH) for m in range(M)]
        dut.a_rows.value = _pack(row_words, K * A_WIDTH)

        await _alpha_prologue(dut)

        # Record when steady-state streaming begins, so Genus can exclude the
        # alpha prologue from the activity window (read_vcd -start_time).
        # WHY IT MUST BE EXCLUDED: activity is toggles per unit TIME, and en=0
        # throughout the prologue, so those idle cycles depress the average and
        # make this design look artificially low-power. With 6 seeds at M=16 the
        # prologue is ~80% of the dump, which made FIP appear 66% lower power
        # than the classic array -- pure artifact. Emitted rather than computed
        # from a formula so it cannot drift out of step with the test.
        stream_start_ps = int(get_sim_time("ps"))
        (Path(__file__).resolve().parent
         / f"stream_start_saff_m{MODE}_p{PREADD}c{CORR}x{XI}.txt"
         ).write_text(str(stream_start_ps))

        # Stream every column back to back with no gaps.
        dut.en.value = 1
        got = [[None] * N for _ in range(M)]
        collected = 0
        for t in range(N + latency + 3):
            col = t if t < N else N - 1
            dut.col0.value = 1 if (t < N and reseed[t]) else 0
            dut.b_row.value = _pack(b[:, col], A_WIDTH)
            dut.y_row.value = _pack(y[:, col] if t < N else np.zeros(K, dtype=DTYPE),
                                    X_WIDTH)
            await RisingEdge(dut.clk)

            if int(dut.c_valid.value) and collected < N:
                raw = int(dut.c_out.value)
                for m in range(M):
                    field = (raw >> (m * OUT_WIDTH)) & ((1 << OUT_WIDTH) - 1)
                    got[m][collected] = _to_signed(field, OUT_WIDTH)
                collected += 1

        assert collected == N, (
            f"seed={seed} MODE={MODE}: retired {collected}/{N} columns -- "
            f"pipeline stalled, so this is not free-running")

        for m in range(M):
            for n in range(N):
                errs.append(got[m][n] - int(ref[m][n]))
                if got[m][n] == int(ref[m][n]):
                    n_pass += 1
                else:
                    n_fail += 1
                    if EXACT and n_fail <= 6:
                        dut._log.error(
                            f"seed={seed} MODE={MODE} m={m} n={n}: "
                            f"got {got[m][n]}, exp {int(ref[m][n])}")

    total = n_pass + n_fail
    alg = "FFIP" if MODE == 1 else "FIP"

    if not EXACT:
        # Approximate point: the deviation IS the result. Reported on the same
        # basis as the stop-and-wait sweep so the two are directly comparable --
        # the arithmetic is identical, only the throughput changed, so these RMSE
        # values should reproduce the earlier ones. That makes this a cross-check
        # on the free-running rewrite as well as a measurement.
        e = np.array(errs, dtype=np.float64)
        rmse = float(np.sqrt(np.mean(e ** 2)))
        line = (f"{MODE},{PREADD},{CORR},{XI},{TRUNC},{SA_RESEED},{n_fail},"
                f"{total},{rmse:.4f},{int(np.max(np.abs(e)))},"
                f"{float(np.mean(e)):.4f}")
        dut._log.info(f"{alg} FREE-RUNNING approx (preadd={PREADD} corr={CORR} "
                      f"xi={XI} trunc={TRUNC} reseed={SA_RESEED}): "
                      f"RMSE={rmse:.2f} max|err|={int(np.max(np.abs(e)))} "
                      f"mean={float(np.mean(e)):+.2f} over {total} outputs")
        if RESULT_FILE:
            with open(RESULT_FILE, "a") as fh:
                fh.write(line + "\n")
        return
    assert n_fail == 0, f"{n_fail}/{total} free-running {alg} outputs wrong"
    dut._log.info(f"{alg} FREE-RUNNING: {n_pass}/{total} bit-exact vs golden "
                  f"model, 1 column/cycle (M={M} K={K} N={N}, latency={latency})")
