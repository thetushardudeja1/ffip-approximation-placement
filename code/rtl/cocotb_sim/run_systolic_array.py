"""Local cocotb+Icarus runner for systolic_array.sv.

Default: verify the EXACT build (point A) is still bit-exact after the C2
refactor — the regression gate.

  python code/rtl/cocotb_sim/run_systolic_array.py

Sweep the C1 placement comparison (points A / D / E at matched approximation
strength) — this is the RTL-level version of the golden-model experiment in
code/golden_model/error_injection.py:

  python code/rtl/cocotb_sim/run_systolic_array.py --sweep
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
RTL = HERE.parent

# cocotb's Icarus runner emits FST, but Genus's read_vcd needs VCD. fst2vcd ships
# with the gtkwave bundled inside the Icarus install -- no extra tool to install.
FST2VCD = Path(r"C:\iverilog\gtkwave\bin\fst2vcd.exe")


def _set_dims(m, k, n):
    """Set the array dimensions for BOTH the elaboration parameters and the
    test's environment, from one place.

    They have to agree: the parameters shape the hardware and the env vars shape
    the stimulus/checking. Setting only one silently compares an M=8 design
    against M=3 reference data, which looks like a functional bug in the RTL.
    """
    global M, K, N
    M, K, N = m, k, n
    os.environ["SA_M"] = str(m)
    os.environ["SA_K"] = str(k)
    os.environ["SA_N"] = str(n)


def _build_key(mode, preadd, corr, xi, alpha_reuse, alpha_shared) -> str:
    """The build-directory name, defined in ONE place.

    It was duplicated once (the VCD lookup rebuilt the string by hand) and
    promptly went stale when ALPHA_SHARED added an `_s` field, so the dumps were
    written but never found -- the same failure as the sweep scraper that missed
    the report dir's `x0` suffix. Anything needing this name calls this.
    """
    return (f"m{mode}_p{preadd}_c{corr}_x{xi}"
            f"_a{alpha_reuse}_s{alpha_shared}")


def _sanitize_vcd(path: Path) -> int:
    """Make an Icarus-derived VCD readable by Genus, returning the number of
    scope declarations rewritten.

    Icarus emits `$scope generate <name> $end` for generate blocks. `generate`
    is NOT one of the VCD standard's scope types (module / task / function /
    begin / fork), and Genus's Joules-based VCD parser rejects it:
        Error : STIM-1010 [StimError] Parse error reading file '...' :
              : syntax error around line num 36
    That error is NON-FATAL in Genus -- even under -abort_on_error the run
    continues and silently falls back to statistical activity. The first
    VCD-annotated power A/B therefore returned numbers IDENTICAL to the
    statistical ones to all six digits, while the report was stamped as
    VCD-driven. Rewriting the scope type to `begin` (a legal named-block scope,
    which is semantically what a generate block is) is what makes the annotation
    actually happen.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    n = text.count("$scope generate ")
    fixed = text.replace("$scope generate ", "$scope begin ")

    # SECOND fst2vcd deviation, found only after fixing the first (the parse
    # error moved from line 36 to line 1241): it emits a BARE `$dumpvars`
    # directly before `#0`, with no closing `$end`. The standard requires
    # `$dumpvars <initial values> $end`. Verified there is no dangling `$end`
    # anywhere after it, so simply dropping the directive is safe -- the values
    # that follow `#0` are then ordinary time-0 value changes, which is
    # semantically identical and legal.
    lines = [ln for ln in fixed.splitlines(keepends=True)
             if ln.strip() != "$dumpvars"]
    fixed = "".join(lines)

    path.write_text(fixed, encoding="utf-8")
    return n

SOURCES = [
    "pe.sv", "preadder.sv", "approx_adder.sv", "correction_unit.sv",
    "accumulator.sv", "correction_term_unit.sv", "mac_lane.sv",
    "systolic_array.sv",
]

M, K, N = 3, 8, 6   # overridable with --m/--k/--n; see _set_dims


def run_point(mode, preadd, corr, results_csv, alpha_reuse=0, xi=0, vcd=None,
              alpha_shared=0):
    os.environ["SA_MODE"] = str(mode)
    os.environ["SA_PREADD_APPROX"] = str(preadd)
    os.environ["SA_CORR_APPROX"] = str(corr)
    os.environ["SA_XI_APPROX"] = str(xi)
    os.environ["SA_RESULT_FILE"] = str(results_csv)

    key = (_build_key(mode, preadd, corr, xi, alpha_reuse, alpha_shared)
           + (f"_M{M}K{K}" if (M, K) != (3, 8) else ""))
    sources = list(SOURCES)
    build_args = []
    test_args = []
    # NOTE on waveform dumping: a hand-written $dumpvars module does NOT work
    # under cocotb's Icarus runner. It compiles and elaborates fine (naming it a
    # second root with `-s`), but vvp then prints "VCD info: dumping is
    # suppressed." and writes nothing -- cocotb suppresses dumping unless it set
    # the dump up itself. Running the very same sim.vvp by hand DOES produce the
    # file, which is what proved the RTL side was fine and the runner was the
    # blocker. So use cocotb's own waves= mechanism.

    runner = get_runner("icarus")
    runner.build(
        sources=[str(RTL / s) if not str(s).startswith(str(HERE)) else str(s)
                 for s in sources],
        hdl_toplevel="systolic_array",
        build_dir=str(HERE / f"sim_build_sa_{key}"),
        parameters={
            "MODE": mode, "M": M, "K": K,
            "PREADD_APPROX_BITS": preadd,
            "CORR_APPROX_BITS": corr,
            "XI_APPROX_BITS": xi,
            "ALPHA_REUSE": alpha_reuse,
            "ALPHA_SHARED": alpha_shared,
        },
        timescale=("1ns", "1ps"),
        always=True,
        build_args=build_args,
        waves=bool(vcd),
    )
    runner.test(
        hdl_toplevel="systolic_array",
        test_module="test_systolic_array",
        test_dir=str(HERE),
        results_xml=f"res_{key}.xml",
        test_args=test_args,
        waves=bool(vcd),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", action="store_true",
                    help="run the A/D/E placement comparison instead of just point A")
    ap.add_argument("--bits", type=int, default=4,
                    help="approximation strength L for the D/E comparison")
    ap.add_argument("--alpha-reuse", action="store_true",
                    help="verify the ALPHA_REUSE power optimization is still exact")
    ap.add_argument("--alpha-shared", action="store_true",
                    help="verify ALPHA_SHARED (one time-multiplexed alpha unit "
                         "instead of M replicas) is still bit-exact")
    ap.add_argument("--vcd", action="store_true",
                    help="dump VCDs for activity-driven power analysis in Genus "
                         "(read_vcd), instead of Genus's statistical defaults")
    ap.add_argument("--m", type=int, default=3, help="output rows M")
    ap.add_argument("--k", type=int, default=8, help="K (must be a multiple of 4)")
    ap.add_argument("--n", type=int, default=6, help="output columns N")
    ap.add_argument("--clk-ns", type=float, default=2.0,
                    help="clock period for the VCD dump; must equal the "
                         "synthesis clock period (default 2.0 ns)")
    args = ap.parse_args()

    if args.k % 4:
        ap.error(f"K must be a multiple of 4 (mac_lane chains K/4 PEs); got {args.k}")
    _set_dims(args.m, args.k, args.n)
    if (args.m, args.k, args.n) != (3, 8, 6):
        print(f"(array dimensions M={M} K={K} N={N})")

    results_csv = HERE / "approx_results.csv"

    if args.vcd:
        # One VCD per configuration whose power is being compared. This exists
        # because the project's biggest power claim -- ALPHA_REUSE cutting total
        # power ~44% -- was measured with Genus's DEFAULT statistical switching
        # activity, and the optimization's whole mechanism is "this logic stops
        # toggling after column 0". Default activity estimation cannot know that,
        # so the number has to be re-measured against real simulated activity
        # before it can be quoted. FFIP (MODE=1) only: that is the algebra the
        # claim is about.
        out = HERE / "vcd"
        out.mkdir(exist_ok=True)
        # Match the synthesis clock so Genus needs no activity rescaling -- see
        # test_systolic_array.py's note on SA_CLK_NS. 2.0 ns is the fairness
        # matrix's operating point.
        os.environ["SA_CLK_NS"] = str(args.clk_ns)
        print(f"(VCD captured at a {args.clk_ns} ns clock to match synthesis)")
        for ar in (0, 1):
            print(f"\n########## VCD dump: MODE=1 ALPHA_REUSE={ar} ##########")
            run_point(1, 0, 0, results_csv, alpha_reuse=ar, vcd=True)
            # The dumper writes dump.vcd into whatever directory the simulation
            # ran in; find it and give it a name that identifies the config.
            # cocotb names the dump itself; accept whatever waveform it produced.
            # Genus's read_vcd needs VCD, so an FST has to be converted (iverilog
            # ships fst2vcd) -- flag it rather than silently handing Genus a file
            # it cannot parse.
            bd = HERE / f"sim_build_sa_{_build_key(1, 0, 0, 0, ar, 0)}"
            found = sorted(bd.rglob("*.vcd")) + sorted(bd.rglob("*.fst"))
            if not found:
                print("  !! no waveform produced — check the run above")
                continue
            src = found[0]
            dest = out / f"sa_m1_ar{ar}{src.suffix}"
            if dest.exists():
                dest.unlink()
            src.replace(dest)
            print(f"  -> {dest.name}  {dest.stat().st_size / 1e6:.2f} MB")
            if dest.suffix == ".fst":
                vcd_out = dest.with_suffix(".vcd")
                if not FST2VCD.exists():
                    print(f"     !! {FST2VCD} not found; Genus needs VCD, not FST")
                    continue
                with open(vcd_out, "w") as fh:
                    subprocess.run([str(FST2VCD), str(dest)], stdout=fh, check=True)
                n_fixed = _sanitize_vcd(vcd_out)
                print(f"  -> {vcd_out.name}  "
                      f"{vcd_out.stat().st_size / 1e6:.2f} MB (for read_vcd)"
                      + (f"  [{n_fixed} generate-scopes rewritten]" if n_fixed
                         else ""))
        return

    if args.alpha_shared:
        # ONE alpha unit time-multiplexed across rows instead of M replicas.
        # This is the fix for FFIP having MORE multipliers than the classic
        # array (M*K + K/2 vs M*K); shared makes it M*K/2 + K. It must stay
        # bit-exact -- it is a pure hardware-sharing change, not an
        # approximation, so any mismatch is a real bug.
        for mode in (0, 1):
            print(f"\n########## ALPHA_SHARED=1, exact, MODE={mode} ##########")
            run_point(mode, 0, 0, results_csv, alpha_shared=1)
        print("\nALPHA_SHARED check complete — see PASS/FAIL above.")
        return

    if args.alpha_reuse:
        # Exact build, both algebras, alpha computed once per row and held.
        # Must stay bit-exact — this is a power optimization, not an
        # approximation, so any mismatch is a real bug.
        for mode in (0, 1):
            print(f"\n########## ALPHA_REUSE=1, exact, MODE={mode} ##########")
            run_point(mode, 0, 0, results_csv, alpha_reuse=1)
        print("\nALPHA_REUSE check complete — see PASS/FAIL above.")
        return

    if not args.sweep:
        # Regression gate: exact build, both modes.
        for mode in (0, 1):
            print(f"\n########## EXACT (point A), MODE={mode} ##########")
            run_point(mode, 0, 0, results_csv)
        print("\nExact regression complete — see PASS/FAIL above.")
        return

    # PARETO sweep. Matched-L comparison is NOT apples-to-apples: site D is 24
    # nine-bit adders (L=4 removes 44% of each carry chain) while site E is 6
    # twenty-eight-bit adders (L=4 removes 14%). So sweep L per site and compare
    # accuracy against the PPA saving synthesis reports for the same point.
    results_csv.write_text(
        "mode,preadd_bits,corr_bits,xi_bits,n_diff,n_total,rmse,max_abs_err,mean_err\n")

    L_LIST = [2, 4, 6, 8, 12]
    for mode in (0, 1):
        print(f"\n########## A exact, MODE={mode} ##########")
        run_point(mode, 0, 0, results_csv)
        for L in L_LIST:
            print(f"\n########## D pre-adder L={L}, MODE={mode} ##########")
            run_point(mode, L, 0, results_csv)
        for L in L_LIST:
            print(f"\n########## E corr-subtract L={L}, MODE={mode} ##########")
            run_point(mode, 0, L, results_csv)
        for L in L_LIST:
            print(f"\n########## XI alpha-compute L={L}, MODE={mode} ##########")
            run_point(mode, 0, 0, results_csv, xi=L)

    print(f"\n=== sweep complete -> {results_csv} ===")
    print(results_csv.read_text())


if __name__ == "__main__":
    sys.exit(main())
