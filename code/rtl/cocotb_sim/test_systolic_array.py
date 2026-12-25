"""cocotb test for systolic_array.sv — drives the two-phase stop-and-wait
protocol from Python and checks every C[m,n] against code/golden_model/ffip.py.

WHY THIS EXISTS: systolic_array_tb.sv cannot be simulated by Icarus — it assigns
through variable indices into a nested packed array (`a_rows[m][k] = ...`),
which iverilog rejects as a non-constant index. That testbench is verified under
Xcelium and is left untouched; this module is the LOCAL equivalent, so C2 work
can iterate on Windows without a server round-trip.

It also parameterizes the two C1 approximation sites, so the same test drives
fairness-matrix points A / D / E:
    PREADD_APPROX_BITS -> site D (pre-adder, C1's WRONG place)
    CORR_APPROX_BITS   -> site E (correction path, C1's RIGHT place)
At the exact point (both 0) every output must match bit-for-bit. At approximate
points the deviation from exact IS the measurement, so this reports error
statistics instead of asserting equality.
"""
import os
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "golden_model"))
import numpy as np
from ffip import classic_matmul, DTYPE

M = int(os.environ.get("SA_M", "3"))
K = int(os.environ.get("SA_K", "8"))
N = int(os.environ.get("SA_N", "6"))
A_WIDTH = int(os.environ.get("SA_A_WIDTH", "8"))
X_WIDTH = int(os.environ.get("SA_X_WIDTH", "9"))
OUT_WIDTH = int(os.environ.get("SA_OUT_WIDTH", "28"))
NUM_PE = K // 4

PREADD = int(os.environ.get("SA_PREADD_APPROX", "0"))
CORR = int(os.environ.get("SA_CORR_APPROX", "0"))
XI = int(os.environ.get("SA_XI_APPROX", "0"))
SEEDS = [int(s) for s in os.environ.get("SA_SEEDS", "1,2,3,4,5,6").split(",")]


def _pack(values, width):
    """Pack a list into one integer, element i at bit offset i*width.

    Matches SystemVerilog packed-array layout: for `logic [N-1:0][W-1:0] v`,
    v[i] occupies bits [i*W +: W].
    """
    mask = (1 << width) - 1
    out = 0
    for i, v in enumerate(values):
        out |= (int(v) & mask) << (i * width)
    return out


def _to_signed(v, bits):
    v = int(v) & ((1 << bits) - 1)
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


async def _reset(dut):
    dut.resetn.value = 0
    dut.recur_en.value = 0
    dut.mac_en.value = 0
    dut.corr_en.value = 0
    dut.col0.value = 0
    dut.load_out.value = 0
    dut.clear_out.value = 1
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
    dut.clear_out.value = 0


async def _alpha_prologue(dut):
    """Fill the shared alpha store: one row at a time, NUM_PE pulses each.

    Only meaningful when ALPHA_SHARED=1; harmless otherwise (the per-row units
    ignore these inputs), so it runs unconditionally and keeps one code path.

    NUM_PE pulses per row is not arbitrary: correction_term_unit is a PIPELINE of
    NUM_PE registered PEs, so its output tap is only valid once the chain has
    filled. Loading earlier latches a partial sum -- the exact bug that made the
    first ALPHA_REUSE attempt fail. Because every stage recomputes from
    constant-per-row inputs, those same NUM_PE pulses also flush the previous
    row's data, so no explicit flush is needed between rows.
    """
    for m in range(M):
        dut.alpha_row.value = m
        dut.alpha_calc_en.value = 1
        for _ in range(NUM_PE):
            await RisingEdge(dut.clk)
        dut.alpha_calc_en.value = 0
        dut.alpha_calc_load.value = 1
        await RisingEdge(dut.clk)
        dut.alpha_calc_load.value = 0


async def _run_one(dut, a, b, mode):
    """Stream all N columns; return the RTL's C matrix as a list of lists."""
    y = np.zeros((K, N), dtype=DTYPE)
    y[:, 0] = b[:, 0]
    y[:, 1:] = b[:, 1:] - b[:, :-1]

    await _reset(dut)

    # a_rows is [M-1:0][K-1:0][A_WIDTH-1:0]: pack each row, then pack the rows.
    row_words = [_pack(a[m], A_WIDTH) for m in range(M)]
    dut.a_rows.value = _pack(row_words, K * A_WIDTH)

    # Must come AFTER a_rows is driven — the shared unit reads a_rows[alpha_row].
    await _alpha_prologue(dut)

    got = [[None] * N for _ in range(M)]

    for n in range(N):
        dut.col0.value = 1 if n == 0 else 0
        dut.b_row.value = _pack(b[:, n], A_WIDTH)
        dut.y_row.value = _pack(y[:, n], X_WIDTH)

        # Phase 1: advance the pre-adder/recurrence to column n.
        dut.recur_en.value = 1
        await RisingEdge(dut.clk)
        dut.recur_en.value = 0

        # Phase 2: drain the PE chain (one pulse per chained PE).
        dut.mac_en.value = 1
        for _ in range(NUM_PE):
            await RisingEdge(dut.clk)
        dut.mac_en.value = 0

        # Phase 3: apply corrections, then latch the result.
        dut.corr_en.value = 1
        await RisingEdge(dut.clk)
        dut.corr_en.value = 0
        dut.load_out.value = 1
        await RisingEdge(dut.clk)
        dut.load_out.value = 0
        await RisingEdge(dut.clk)

        raw = int(dut.c_out.value)
        for m in range(M):
            field = (raw >> (m * OUT_WIDTH)) & ((1 << OUT_WIDTH) - 1)
            got[m][n] = _to_signed(field, OUT_WIDTH)

    return got


@cocotb.test()
async def systolic_array_matches_golden(dut):
    # Clock period matters for power, not for correctness. Genus derives
    # switching activity from a VCD as toggles per unit TIME, so a VCD captured
    # at 10 ns while the design is synthesized at 2.0 ns would understate every
    # toggle rate by 5x and make the power numbers quietly wrong. When dumping a
    # VCD for read_vcd, drive this from the synthesis clock (SA_CLK_NS) so no
    # rescaling is needed; the default stays 10 ns for ordinary functional runs.
    clk_ns = float(os.environ.get("SA_CLK_NS", "10"))
    cocotb.start_soon(Clock(dut.clk, clk_ns, unit="ns").start())
    mode = int(os.environ.get("SA_MODE", "1"))
    exact = (PREADD == 0 and CORR == 0 and XI == 0)

    n_pass = n_fail = 0
    errors = []

    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        a = rng.integers(-64, 64, size=(M, K)).astype(DTYPE)
        b = rng.integers(-64, 64, size=(K, N)).astype(DTYPE)
        ref = classic_matmul(a, b)

        got = await _run_one(dut, a, b, mode)

        for m in range(M):
            for n in range(N):
                diff = got[m][n] - int(ref[m][n])
                if diff == 0:
                    n_pass += 1
                else:
                    n_fail += 1
                    errors.append(diff)
                    if exact and n_fail <= 5:
                        dut._log.error(
                            f"seed={seed} m={m} n={n}: got {got[m][n]}, exp {int(ref[m][n])}")

    total = n_pass + n_fail
    if exact:
        assert n_fail == 0, (
            f"{n_fail}/{total} outputs wrong at APPROX_BITS=0 — the C2 refactor "
            f"broke exact behavior")
        dut._log.info(
            f"EXACT (point A): {n_pass}/{total} outputs bit-exact vs golden model "
            f"(MODE={mode}, seeds={SEEDS})")
    else:
        arr = np.array(errors, dtype=float) if errors else np.zeros(1)
        rmse = float(np.sqrt((arr ** 2).mean()))
        if PREADD:
            site = "D (pre-adder, amplified)"
        elif CORR:
            site = "E (correction subtract, additive)"
        else:
            site = "XI (alpha compute, additive)"
        dut._log.info(
            f"APPROX point {site}: preadd={PREADD} corr={CORR} xi={XI} MODE={mode} — "
            f"{n_fail}/{total} outputs differ, RMSE={rmse:.2f}, "
            f"max|err|={int(np.abs(arr).max())}, mean_err={arr.mean():.2f}")
        # Record for the caller to aggregate across design points.
        with open(os.environ.get("SA_RESULT_FILE", "approx_results.csv"), "a") as f:
            f.write(f"{mode},{PREADD},{CORR},{XI},{n_fail},{total},{rmse:.4f},"
                    f"{int(np.abs(arr).max())},{arr.mean():.4f}\n")
