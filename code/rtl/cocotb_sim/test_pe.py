"""Minimal cocotb test proving a fully-LOCAL (Windows) cocotb + Icarus flow
works against our clean RTL, with no server/Xcelium involvement. Checks pe.sv
computes resulta = x0*y0 + x1*y1 + chainin over random signed vectors.
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

CHAIN_WIDTH = 23
XW = 9  # x0/x1/y0/y1 width


def _mask(v, bits):
    return v & ((1 << bits) - 1)


def _to_signed(v, bits):
    v = int(v)
    if v & (1 << (bits - 1)):
        v -= (1 << bits)
    return v


@cocotb.test()
async def pe_matches_reference(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.resetn.value = 0
    dut.en.value = 0
    for s in ("x0", "y0", "x1", "y1", "chainin"):
        getattr(dut, s).value = 0
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.resetn.value = 1
    dut.en.value = 1

    rng = random.Random(0)
    fails = 0
    for i in range(200):
        x0 = rng.randint(-256, 255); y0 = rng.randint(-256, 255)
        x1 = rng.randint(-256, 255); y1 = rng.randint(-256, 255)
        ci = rng.randint(-100000, 100000)
        dut.x0.value = _mask(x0, XW); dut.y0.value = _mask(y0, XW)
        dut.x1.value = _mask(x1, XW); dut.y1.value = _mask(y1, XW)
        dut.chainin.value = _mask(ci, CHAIN_WIDTH)
        await RisingEdge(dut.clk)     # inputs registered into resulta here
        await Timer(1, unit="ns")    # let NBA settle before reading
        got = _to_signed(dut.resulta.value, CHAIN_WIDTH)
        exp = x0 * y0 + x1 * y1 + ci
        if got != exp:
            fails += 1
            dut._log.error(f"i={i}: got {got}, expected {exp}")
    assert fails == 0, f"{fails}/200 mismatches"
    dut._log.info("PE matches x0*y0 + x1*y1 + chainin over 200 random signed vectors")
