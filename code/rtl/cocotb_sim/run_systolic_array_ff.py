"""Runner for the FREE-RUNNING FIP/FFIP array.

  python code/rtl/cocotb_sim/run_systolic_array_ff.py
  python code/rtl/cocotb_sim/run_systolic_array_ff.py --m 16 --k 16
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
# Reuse the VCD sanitizer rather than copying it: fst2vcd has TWO deviations
# Genus rejects (`$scope generate`, and a bare `$dumpvars` with no `$end`), and
# a second copy of that logic would inevitably drift from the first.
from run_systolic_array import FST2VCD, _sanitize_vcd  # noqa: E402

SOURCES = [
    "pe.sv", "preadder.sv", "approx_adder.sv", "correction_unit.sv",
    "correction_term_unit.sv", "systolic_array_ff.sv",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--modes", default="0,1")
    ap.add_argument("--vcd", action="store_true",
                    help="dump VCDs for Genus read_vcd (activity-driven power)")
    ap.add_argument("--clk-ns", type=float, default=4.0,
                    help="VCD capture clock; MUST equal the synthesis period, "
                         "since activity is toggles per unit TIME (default 4.0, "
                         "the free-running matrix's operating point)")
    ap.add_argument("--reseed", type=int, default=0,
                    help="re-seed the FFIP recurrence every R columns "
                         "(0 = never = plain FFIP, 1 = every column = FIP "
                         "accuracy with FFIP registers)")
    ap.add_argument("--trunc", type=int, default=0,
                    help="Fix B: drop this many LSBs of the FFIP recurrence "
                         "state. This IS approximation at site D, so its error "
                         "compounds unless --reseed bounds the window.")
    ap.add_argument("--preadd", type=int, default=0, help="site D bits")
    ap.add_argument("--corr", type=int, default=0, help="site E bits")
    ap.add_argument("--xi", type=int, default=0, help="site XI bits")
    ap.add_argument("--power-cols", type=int, default=0,
                    help="VCD-for-power mode: ONE seed, ONE alpha prologue, then "
                         "this many streamed columns. Required for a valid power "
                         "comparison -- see the note below.")
    args = ap.parse_args()

    # ⚠️ DUTY-CYCLE MATCHING. Genus derives activity as toggles per unit TIME, so
    # a VCD containing idle cycles reports proportionally lower power. The default
    # test does 6 seeds, each with its own alpha prologue during which en=0 and the
    # whole datapath is stalled -- at M=16 that prologue is 80 cycles against ~16
    # cycles of streaming, so the dump is ~80% IDLE. The classic array has no
    # prologue and its dump is ~0% idle. Comparing those two VCDs made FIP look
    # 66% lower power than the classic array, which is a measurement artifact, not
    # a result. Power mode therefore runs ONE prologue and streams many columns so
    # both designs are near-100% busy and the residual mismatch is a few percent.
    if args.power_cols:
        args.n = args.power_cols
        os.environ["SA_SEEDS"] = "1"
        print(f"(power mode: 1 seed, 1 prologue, {args.n} streamed columns)")

    if args.k % 4:
        ap.error(f"K must be a multiple of 4 (K/4 chained PEs); got {args.k}")

    os.environ["SA_M"] = str(args.m)
    os.environ["SA_K"] = str(args.k)
    os.environ["SA_N"] = str(args.n)
    os.environ["SA_PREADD_APPROX"] = str(args.preadd)
    os.environ["SA_CORR_APPROX"] = str(args.corr)
    os.environ["SA_XI_APPROX"] = str(args.xi)
    os.environ["SA_RESEED_R"] = str(args.reseed)
    # Mirror the RTL parameter so the test knows this is an approximate build.
    os.environ["SA_RECUR_TRUNC"] = str(args.trunc)
    site_tag = f"p{args.preadd}c{args.corr}x{args.xi}"
    if args.reseed:
        site_tag += f"r{args.reseed}"
    if args.trunc:
        site_tag += f"t{args.trunc}"
    if args.vcd:
        os.environ["SA_CLK_NS"] = str(args.clk_ns)
        print(f"(VCD capture at {args.clk_ns} ns to match synthesis)")
    out = HERE / "vcd"
    out.mkdir(exist_ok=True)

    for mode in [int(x) for x in args.modes.split(",")]:
        alg = "FFIP" if mode == 1 else "FIP"
        print(f"\n########## {alg} free-running, M={args.m} K={args.k} ##########")
        os.environ["SA_MODE"] = str(mode)
        bd = HERE / f"sim_build_saff_m{mode}_M{args.m}K{args.k}_{site_tag}"
        runner = get_runner("icarus")
        runner.build(
            sources=[str(RTL / s) for s in SOURCES],
            hdl_toplevel="systolic_array_ff",
            build_dir=str(bd),
            parameters={"MODE": mode, "M": args.m, "K": args.k,
                        "PREADD_APPROX_BITS": args.preadd,
                        "CORR_APPROX_BITS": args.corr,
                        "XI_APPROX_BITS": args.xi,
                        "RECUR_TRUNC": args.trunc},
            timescale=("1ns", "1ps"),
            always=True,
            waves=args.vcd,
        )
        runner.test(
            hdl_toplevel="systolic_array_ff",
            test_module="test_systolic_array_ff",
            test_dir=str(HERE),
            results_xml=f"res_saff_m{mode}_M{args.m}K{args.k}_{site_tag}.xml",
            waves=args.vcd,
        )
        if not args.vcd:
            continue
        found = sorted(bd.rglob("*.fst")) + sorted(bd.rglob("*.vcd"))
        if not found:
            print("  !! no waveform produced")
            continue
        src = found[0]
        dest = out / (f"saff_{alg.lower()}_M{args.m}K{args.k}_{site_tag}"
                      f"{src.suffix}")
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
