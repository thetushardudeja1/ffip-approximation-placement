#!/bin/bash
# Launch Genus safely. Usage:  ./run_genus.sh <MODE 0|1> <TAG>
#   ./run_genus.sh 1 ffip
#   ./run_genus.sh 0 fip
#
# IMPORTANT — must be launched with the Cadence environment already sourced.
# The login shell is bash, but the tools are configured in ~/.cshrc, so `genus`
# is NOT on PATH by default. Invoke it as:
#     csh -c "source ~/.cshrc; bash run_genus.sh 1 ffip"
# (csh sets the env, bash inherits it). Running this script bare gives
# "genus: command not found".
#
# Why each flag (from `genus -help` on this install, version 21.14-s082):
#   -batch           "exit after processing files". WITHOUT THIS Genus drops to an
#                    interactive prompt after the script finishes OR errors, and
#                    hangs forever when stdin isn't a terminal. This is what
#                    stalled the 2026-07-24 run for 33 min at ~0% CPU.
#   -abort_on_error  "exit on script error" — fail fast and loudly instead of
#                    limping on with a half-built design.
#   -no_gui          headless; there's no display over SSH anyway.
#   -overwrite       "overwrite default logfiles". Without it Genus APPENDS AN
#                    INTEGER to the log name (synth_ffip.log -> synth_ffip.log1),
#                    so a re-run silently writes elsewhere and `tail`ing the
#                    original shows STALE output from the previous run. That is
#                    exactly how the 2026-07-24 failure got misdiagnosed.
#   < /dev/null      belt-and-braces: even if a prompt appears it gets EOF
#                    instead of blocking.
#
# NOTE: no -legacy_ui. This script uses set_db/common-UI commands; -legacy_ui
# selects the OLD command set (set_attribute etc.) and the two must not be mixed.

# Usage: run_genus.sh <MODE> <TAG> <PERIOD_ns> <PREADD_APPROX> <CORR_APPROX>
#                     [USE_PHYSICAL] [RETIME] [EFFORT] [XI] [ALPHA_REUSE]
#                     [TOP_KIND] [MULT_KIND] [MARLIN_LEVEL]
#
# TOP_KIND picks the top module: "ffip" -> systolic_array (default),
# "baseline" -> baseline_array (the classic array). The classic points ignore
# MODE/PREADD/CORR/XI entirely and use MULT_KIND/MARLIN_LEVEL instead:
#     point A (classic exact)   : ... baseline 0 0
#     point B (classic + MARLIN): ... baseline 1 32     <- iso-accuracy level
MODE="${1:-1}"
TAG="${2:-ffip}"
PERIOD="${3:-2.0}"        # ns
PREADD="${4:-0}"          # site D  bits (pre-adder, amplified)
CORR="${5:-0}"            # site E  bits (correction subtract, additive)
USE_PHYS="${6:-1}"        # 1 = read LEF -> PLE interconnect
RETIME="${7:-0}"
EFFORT="${8:-high}"
XI="${9:-0}"              # site XI bits (alpha/xi compute, additive)
ALPHA_REUSE="${10:-0}"
TOP_KIND="${11:-ffip}"    # ffip | baseline
MULT_KIND="${12:-0}"      # baseline only: 0 = exact (A), 1 = MARLIN (B)
MARLIN_LEVEL="${13:-0}"   # baseline only: MARLIN's level numbering, 0 = exact
# VCD of a real simulation, for activity-driven power. Empty = Genus's default
# statistical activity. The VCD's clock MUST equal PERIOD above (activity is
# toggles per unit time), and the VCD must come from the SAME configuration
# being synthesized — annotating an AR=0 dump onto an AR=1 netlist would report
# the optimization as doing nothing.
VCD_FILE="${14:-}"
# A spec line in run_parallel.sh is word-split, so an empty argument cannot be
# expressed positionally -- "" simply disappears and every later argument shifts
# by one, which would silently mis-assign M, K and the Fix B/C knobs. Callers
# pass the sentinel NONE instead.
[ "$VCD_FILE" = "NONE" ] && VCD_FILE=""
ALPHA_SHARED="${15:-0}"   # 1 = one time-multiplexed alpha unit instead of M
# Array dimensions. NOT folded into RUN_TAG on purpose -- every scraper in this
# directory rebuilds that string by hand, and changing its shape has already
# broken one sweep silently. Give size variants a distinct TAG instead.
ARR_M="${16:-3}"
ARR_K="${17:-8}"          # must be a multiple of 4
# Start of the activity window in ps, from the testbench's own record of when
# steady-state streaming begins. Excludes the alpha prologue, without which the
# power comparison between algebras is invalid (see the tcl's read_vcd block).
VCD_START_PS="${18:-0}"
# Fix B: LSBs dropped from the FFIP recurrence state (0 = full precision).
# Fix C: MARLIN approximate multipliers inside the restructured PE.
RECUR_TRUNC="${19:-0}"
PE_MULT_KIND="${20:-0}"
PE_MARLIN_LEVEL="${21:-0}"
# Fix D groundwork: area probe that bypasses FIP's pre-adders (WRONG ARITHMETIC,
# area comparison only) to bound what fused add-multiply could recover.
PREADD_BYPASS="${22:-0}"
# Optional per-run scratch directory, for run_parallel.sh. Empty = run in the
# synth directory exactly as before (every serial script relies on that).
RUNDIR="${23:-}"
# 1 = keep module boundaries so the pre-adder's cell composition is readable
# (Fix D fusion probe). Changes the result -- structural probe only.
PRESERVE_HIER="${24:-0}"

cd "$(dirname "$0")" || exit 1
SYNTH_DIR="$(pwd)"
TCL_FILE="$SYNTH_DIR/synth_systolic_array.tcl"
RTL_ABS="$(cd "$SYNTH_DIR/../../rtl" && pwd)"

# Concurrent Genus processes in ONE directory collide over the tool's own
# default command/journal files. Give each parallel point its own cwd and hand
# the tcl an absolute RTL path, since its default "../../rtl" is relative to
# the synth dir and would break one level deeper.
RTL_DIR_ARG=""
if [ -n "$RUNDIR" ]; then
    mkdir -p "$SYNTH_DIR/$RUNDIR" || exit 1
    cd "$SYNTH_DIR/$RUNDIR" || exit 1
    RTL_DIR_ARG="set RTL_DIR_IN \"$RTL_ABS\";"
    echo "=== scratch dir: $SYNTH_DIR/$RUNDIR (rtl: $RTL_ABS) ==="
fi

# Keep Cadence library housekeeping inside this project dir. The home ~/cds.lib
# has a `DEFINE <personal lib>` line that previously caused tool artifacts to leak into
# an unrelated coursework folder.
if [ ! -f ./cds.lib ]; then
    echo "DEFINE worklib ./worklib" > ./cds.lib
fi

RUN_TAG="${TAG}_${PERIOD}ns_p${PREADD}c${CORR}x${XI}"

echo "=== Genus: top=${TOP_KIND} MODE=${MODE} TAG=${TAG} PERIOD=${PERIOD}ns" \
     "preadd=${PREADD} corr=${CORR} xi=${XI} alpha_reuse=${ALPHA_REUSE}" \
     "alpha_shared=${ALPHA_SHARED} M=${ARR_M} K=${ARR_K}" \
     "mult_kind=${MULT_KIND} marlin_level=${MARLIN_LEVEL}" \
     "vcd=${VCD_FILE:-<statistical>}" \
     "phys=${USE_PHYS} retime=${RETIME} effort=${EFFORT} ==="
echo "=== started $(date) ==="

# No `set -e`: we want to REPORT the exit status, not die before printing it.
genus \
    -batch \
    -abort_on_error \
    -no_gui \
    -overwrite \
    -execute "set MODE_PARAM ${MODE}; set DESIGN_TAG ${TAG}; set CLK_PERIOD ${PERIOD}; \
              set PREADD_APPROX ${PREADD}; set CORR_APPROX ${CORR}; set XI_APPROX ${XI}; \
              set ALPHA_REUSE_P ${ALPHA_REUSE}; \
              set TOP_KIND ${TOP_KIND}; set MULT_KIND ${MULT_KIND}; \
              set MARLIN_LEVEL ${MARLIN_LEVEL}; set VCD_FILE \"${VCD_FILE}\"; \
              set ALPHA_SHARED_P ${ALPHA_SHARED}; \
              set ARR_M ${ARR_M}; set ARR_K ${ARR_K}; \
              set VCD_START_PS ${VCD_START_PS}; \
              set RECUR_TRUNC_P ${RECUR_TRUNC}; \
              set PE_MULT_KIND ${PE_MULT_KIND}; \
              set PE_MARLIN_LEVEL ${PE_MARLIN_LEVEL}; \
              set PREADD_BYPASS_P ${PREADD_BYPASS}; \
              set PRESERVE_HIER ${PRESERVE_HIER}; ${RTL_DIR_ARG} \
              set USE_PHYSICAL ${USE_PHYS}; set RETIME ${RETIME}; set EFFORT ${EFFORT}" \
    -files "$TCL_FILE" \
    -log "synth_${RUN_TAG}" \
    < /dev/null
status=$?

echo "=== finished $(date), genus exit status = ${status} ==="
exit $status
