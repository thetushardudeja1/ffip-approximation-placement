"""Local cocotb runner: sweep approx_adder.sv over APPROX_BITS = 0..4 with
Icarus and check each against the Python LOA model. No server.

Usage: python code/rtl/cocotb_sim/run_approx_adder.py
"""
import os
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
RTL = HERE.parent
WIDTH = 9


def main():
    runner = get_runner("icarus")
    for L in (0, 1, 2, 3, 4):
        os.environ["LOA_WIDTH"] = str(WIDTH)
        os.environ["LOA_APPROX_BITS"] = str(L)
        runner.build(
            sources=[str(RTL / "approx_adder.sv")],
            hdl_toplevel="approx_adder",
            build_dir=str(HERE / "sim_build_approx"),
            parameters={"WIDTH": WIDTH, "APPROX_BITS": L},
            timescale=("1ns", "1ps"),
            always=True,
        )
        runner.test(
            hdl_toplevel="approx_adder",
            test_module="test_approx_adder",
            test_dir=str(HERE),
            results_xml=f"results_L{L}.xml",
        )


if __name__ == "__main__":
    main()
