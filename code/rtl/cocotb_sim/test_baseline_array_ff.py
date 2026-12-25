"""cocotb test for baseline_array_ff.sv -- the FREE-RUNNING classic array.

The point of this variant is throughput, so the test's job is to prove BOTH
that the results are right AND that they arrive one per cycle. A design that
produced correct results but stalled would pass a correctness-only test and
silently reintroduce the throughput mismatch this variant exists to remove --
so the retire rate is asserted explicitly.

Weights stream in as one column per cycle; activations are stationary. Results
appear LATENCY = K/2 + 1 cycles behind, one per cycle thereafter.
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

M = int(os.environ.get("BA_M", "3"))
K = int(os.environ.get("BA_K", "8"))
N = int(os.environ.get("BA_N", "6"))
A_WIDTH = int(os.environ.get("BA_A_WIDTH", "8"))
OUT_WIDTH = int(os.environ.get("BA_OUT_WIDTH", "28"))
NUM_PE = K // 2
LATENCY = NUM_PE + 1
SEEDS = [int(s) for s in os.environ.get("BA_SEEDS", "1,2,3,4,5,6").split(",")]


def _pack(values, width):
    mask = (1 << width) - 1
    out = 0
    for i, v in enumerate(values):
        out |= (int(v) & mask) << (i * width)
    return out


def _to_signed(v, bits):
    v = int(v) & ((1 << bits) - 1)
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


@cocotb.test()
async def baseline_ff_matches_classic_matmul(dut):
    cocotb.start_soon(Clock(dut.clk, float(os.environ.get("BA_CLK_NS", "10")),
                            unit="ns").start())

    n_pass = n_fail = 0
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        a = rng.integers(-64, 64, size=(M, K)).astype(DTYPE)
        b = rng.integers(-64, 64, size=(K, N)).astype(DTYPE)
        ref = classic_matmul(a, b)

        dut.resetn.value = 0
        dut.en.value = 0
        dut.a_rows.value = 0
        dut.b_row.value = 0
        for _ in range(3):
            await RisingEdge(dut.clk)
        dut.resetn.value = 1
        dut.en.value = 1

        row_words = [_pack(a[m], A_WIDTH) for m in range(M)]
        dut.a_rows.value = _pack(row_words, K * A_WIDTH)

        # Emitted for the same reason as in test_systolic_array_ff.py: Genus's
        # activity window must start where streaming starts, so the power
        # comparison between designs is over matched duty cycles. This design has
        # no alpha prologue, so its offset is just the reset -- but it still has
        # to be excluded, or the classic array is charged for idle reset cycles
        # the others are not.
        (Path(__file__).resolve().parent / "stream_start_baff.txt").write_text(
            str(int(get_sim_time("ps"))))

        # Stream every column back to back, with no gaps at all: that is the
        # property under test. Feed N columns then LATENCY flush cycles, and
        # collect one result per cycle from the moment the pipeline fills.
        got = [[None] * N for _ in range(M)]
        collected = 0
        for t in range(N + LATENCY + 2):
            col = t if t < N else N - 1          # hold last column while flushing
            dut.b_row.value = _pack(b[:, col], A_WIDTH)
            await RisingEdge(dut.clk)

            if int(dut.c_valid.value) and collected < N:
                raw = int(dut.c_out.value)
                for m in range(M):
                    field = (raw >> (m * OUT_WIDTH)) & ((1 << OUT_WIDTH) - 1)
                    got[m][collected] = _to_signed(field, OUT_WIDTH)
                collected += 1

        # THROUGHPUT ASSERTION: N columns must retire in N consecutive cycles.
        assert collected == N, (
            f"seed={seed}: retired {collected}/{N} columns -- the pipeline "
            f"stalled, so this is not free-running")

        for m in range(M):
            for n in range(N):
                if got[m][n] == int(ref[m][n]):
                    n_pass += 1
                else:
                    n_fail += 1
                    if n_fail <= 5:
                        dut._log.error(
                            f"seed={seed} m={m} n={n}: got {got[m][n]}, "
                            f"exp {int(ref[m][n])}")

    total = n_pass + n_fail
    assert n_fail == 0, f"{n_fail}/{total} free-running classic outputs wrong"
    dut._log.info(f"BASELINE FREE-RUNNING: {n_pass}/{total} bit-exact vs "
                  f"classic_matmul, 1 column/cycle (M={M} K={K} N={N}, "
                  f"latency={LATENCY})")
