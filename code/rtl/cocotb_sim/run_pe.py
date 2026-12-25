"""Local cocotb runner (no server): builds pe.sv with Icarus and runs test_pe.

Usage: python code/rtl/cocotb_sim/run_pe.py
"""
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
RTL = HERE.parent  # code/rtl


def main():
    runner = get_runner("icarus")
    runner.build(
        sources=[str(RTL / "pe.sv")],
        hdl_toplevel="pe",
        build_dir=str(HERE / "sim_build"),
        timescale=("1ns", "1ps"),
        always=True,
    )
    runner.test(
        hdl_toplevel="pe",
        test_module="test_pe",
        test_dir=str(HERE),
    )


if __name__ == "__main__":
    main()
