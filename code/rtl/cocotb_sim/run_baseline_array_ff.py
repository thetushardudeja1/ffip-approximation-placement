"""Runner for the FREE-RUNNING classic array (fairness-matrix point A).

  python code/rtl/cocotb_sim/run_baseline_array_ff.py
  python code/rtl/cocotb_sim/run_baseline_array_ff.py --m 16 --k 16
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
RTL = HERE.parent

sys.path.insert(0, str(HERE))
from run_systolic_array import FST2VCD, _sanitize_vcd  # noqa: E402

SOURCES = ["mult_unit.sv", "baseline_pe.sv", "baseline_array_ff.sv"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--vcd", action="store_true",
                    help="dump a VCD for Genus read_vcd (activity-driven power)")
    ap.add_argument("--clk-ns", type=float, default=4.0,
                    help="VCD capture clock; MUST equal the synthesis period")
    ap.add_argument("--power-cols", type=int, default=0,
                    help="VCD-for-power mode: ONE seed, this many streamed columns, "
                         "so the duty cycle matches the restructured designs' "
                         "power dumps (see run_systolic_array_ff.py's note)")
    args = ap.parse_args()

    if args.power_cols:
        args.n = args.power_cols
        os.environ["BA_SEEDS"] = "1"
        print(f"(power mode: 1 seed, {args.n} streamed columns)")

    if args.k % 2:
        ap.error(f"K must be even (K/2 chained PEs); got {args.k}")

    os.environ["BA_M"] = str(args.m)
    os.environ["BA_K"] = str(args.k)
    os.environ["BA_N"] = str(args.n)
    if args.vcd:
        os.environ["BA_CLK_NS"] = str(args.clk_ns)
        print(f"(VCD capture at {args.clk_ns} ns to match synthesis)")

    bd = HERE / f"sim_build_baff_M{args.m}K{args.k}"
    runner = get_runner("icarus")
    runner.build(
        sources=[str(RTL / s) for s in SOURCES],
        hdl_toplevel="baseline_array_ff",
        build_dir=str(bd),
        parameters={"M": args.m, "K": args.k, "MULT_KIND": 0},
        timescale=("1ns", "1ps"),
        always=True,
        waves=args.vcd,
    )
    runner.test(
        hdl_toplevel="baseline_array_ff",
        test_module="test_baseline_array_ff",
        test_dir=str(HERE),
        results_xml=f"res_baff_M{args.m}K{args.k}.xml",
        waves=args.vcd,
    )

    if args.vcd:
        out = HERE / "vcd"
        out.mkdir(exist_ok=True)
        found = sorted(bd.rglob("*.fst")) + sorted(bd.rglob("*.vcd"))
        if not found:
            print("  !! no waveform produced")
            return
        src = found[0]
        dest = out / f"baff_classic_M{args.m}K{args.k}{src.suffix}"
        if dest.exists():
            dest.unlink()
        src.replace(dest)
        if dest.suffix == ".fst":
            vcd_out = dest.with_suffix(".vcd")
            with open(vcd_out, "w") as fh:
                subprocess.run([str(FST2VCD), str(dest)], stdout=fh, check=True)
            n = _sanitize_vcd(vcd_out)
            print(f"  -> {vcd_out.name}  {vcd_out.stat().st_size/1e6:.2f} MB "
                  f"[{n} generate-scopes rewritten]")


if __name__ == "__main__":
    main()
