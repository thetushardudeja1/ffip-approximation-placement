#!/bin/bash
# POINT B AT SCALE, FREE-RUNNING -- the Week-9 gate's actual opponent.
#
# WHY THIS RUN EXISTS. Point B (MARLIN in a CLASSIC array) was only ever
# synthesized at M=3/K=8, 2.0 ns, stop-and-wait. Every conclusion since then has
# been at M=16/K=16, 4.0 ns, free-running -- and BOTH of those changes are known
# to move the answer:
#   * scaling: the O(K) shared correction hardware amortizes away, which is what
#     turned site XI's -3.5% power at 3x8 into -0.0% at 16x16;
#   * throughput: the classic array's chain is twice as deep, so going
#     free-running costs it +2.7% area vs FIP's +1.7% (skew grows with the SQUARE
#     of chain depth).
# Comparing Fix C (measured at 16x16 free-running) against a 3x8 stop-and-wait
# point B would be exactly the throughput/scale mismatch we already had to fix
# once. So B is rebuilt on identical terms.
#
# Point A is included as the in-run reference rather than reusing the number from
# the main matrix, so a library/effort/version drift shows up as a discrepancy
# instead of silently biasing the gate.
#
# Usage: csh -c "source ~/.cshrc; bash run_point_b_ff.sh [period] [M] [K]"

PERIOD="${1:-4.0}"
AM="${2:-16}"
AK="${3:-16}"
EFFORT="${4:-high}"

cd "$(dirname "$0")" || exit 1

CSV="point_b_ff_${AM}x${AK}.csv"
echo "point,mult_kind,marlin_level,exit,verdict,slack_ps,cell_area_um2,net_area_um2,total_area_um2,cells,power_W" > "$CSV"

# name:multkind:level
POINTS="A_classic:0:0 B_L8:1:8 B_L26:1:26 B_L32:1:32 B_L47:1:47"

for SPEC in $POINTS; do
    NAME=$(echo "$SPEC" | cut -d: -f1)
    MK=$(echo   "$SPEC" | cut -d: -f2)
    LV=$(echo   "$SPEC" | cut -d: -f3)
    TAG="pb${NAME}"

    echo ""
    echo "###### ${NAME} mult=${MK} lvl=${LV} (baseff, free-running) ######"
    # positional: MODE TAG PERIOD PREADD CORR PHYS RETIME EFFORT XI AREUSE
    #             TOPKIND MULTKIND MARLINLEVEL VCD ASHARED M K VCDSTART
    bash run_genus.sh 0 "$TAG" "$PERIOD" 0 0 1 0 "$EFFORT" 0 0 \
         baseff "$MK" "$LV" "" 0 "$AM" "$AK" 0
    st=$?

    RD="./reports_${TAG}_${PERIOD}ns_p0c0x0"
    verdict=$(grep -m1 -oE '^Path 1: (MET|VIOLATED)' "$RD/timing.rpt" 2>/dev/null | awk '{print $3}')
    slack=$(grep -m1 -oE '^Path 1: (MET|VIOLATED) \(-?[0-9]+ ps\)' "$RD/timing.rpt" 2>/dev/null \
            | grep -oE '\-?[0-9]+ ps' | grep -oE '\-?[0-9]+')
    # NOTE: baseff's top module is baseline_array_ff, NOT systolic_array_ff --
    # run_fixes.sh's scraper greps the latter and would silently yield NA here.
    line=$(grep -E '^baseline_array_ff' "$RD/area.rpt" 2>/dev/null | head -1)
    cells=$(echo "$line"      | awk '{print $2}')
    cell_area=$(echo "$line"  | awk '{print $3}')
    net_area=$(echo "$line"   | awk '{print $4}')
    total_area=$(echo "$line" | awk '{print $5}')
    power=$(grep -E '^ *Subtotal' "$RD/power.rpt" 2>/dev/null | head -1 | awk '{print $5}')

    echo "${NAME},${MK},${LV},${st},${verdict:-NA},${slack:-NA},${cell_area:-NA},${net_area:-NA},${total_area:-NA},${cells:-NA},${power:-NA}" >> "$CSV"
    echo "--> ${NAME} verdict=${verdict:-NA} area=${total_area:-NA} power=${power:-NA}"
done

echo ""
echo "============ POINT B FREE-RUNNING PPA COMPLETE ============"
cat "$CSV"
