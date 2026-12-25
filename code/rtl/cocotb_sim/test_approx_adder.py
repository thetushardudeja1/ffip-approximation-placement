"""cocotb test: approx_adder.sv (LOA) must match the Python loa_add model
bit-for-bit, across approximation levels. WIDTH/APPROX_BITS come from env so the
runner can sweep them. Local flow only (iverilog), no server.
"""
import os
import random
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "golden_model"))
from approx_ops import loa_add

WIDTH = int(os.environ.get("LOA_WIDTH", "9"))
L = int(os.environ.get("LOA_APPROX_BITS", "0"))


def _to_signed(v, bits):
    v = int(v)
    if v & (1 << (bits - 1)):
        v -= 1 << bits
    return v


@cocotb.test()
async def loa_matches_model(dut):
    rng = random.Random(1234)
    fails = 0
    for i in range(500):
        a = rng.randint(-(1 << (WIDTH - 1)), (1 << (WIDTH - 1)) - 1)
        b = rng.randint(-(1 << (WIDTH - 1)), (1 << (WIDTH - 1)) - 1)
        dut.a.value = a & ((1 << WIDTH) - 1)
        dut.b.value = b & ((1 << WIDTH) - 1)
        await Timer(1, unit="ns")   # combinational settle
        got = _to_signed(dut.sum.value, WIDTH + 1)
        exp = loa_add(a, b, WIDTH, L)
        if got != exp:
            fails += 1
            if fails <= 5:
                dut._log.error(f"i={i} a={a} b={b}: got {got}, exp {exp}")
    assert fails == 0, f"{fails}/500 mismatches (WIDTH={WIDTH}, APPROX_BITS={L})"
    dut._log.info(f"approx_adder == LOA model over 500 vectors (WIDTH={WIDTH}, APPROX_BITS={L})")
