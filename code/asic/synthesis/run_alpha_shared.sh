#!/bin/bash
# THE A-vs-C COMPARISON, done properly: does FFIP beat a classic array once the
# alpha hardware is shared instead of replicated per row?
#
# BACKGROUND. With one alpha unit PER ROW, FFIP needs M*K + K/2 multipliers vs
# the classic array's M*K -- more, at every M and K -- and synthesis showed it:
# exact FFIP 11247 um^2 / 4.280 mW vs classic 7017 / 2.911 at 2.0 ns (+60% area).
# ALPHA_SHARED time-multiplexes ONE alpha unit across the rows, giving
# M*K/2 + K, which should beat M*K for M > 2 (-17% mults at M=3,K=8).
#
# RUN AT A NON-BINDING CLOCK (3.0 ns default). The iso-frequency control showed
# that at a binding clock the comparison silently rewards whichever logic sits on
# the critical path -- site D's "-11.1% area" shrank to -3.0% once timing had
# slack. FFIP closes 3.0 ns with +121 ps to spare. NOTE FIP was still binding at
# 3.0 ns (0-1 ps), so use 4.0 ns if FIP points are added here.
#
# Points:
#   A_classic  : baseline_array, exact multipliers        -- the honest reference
#   C_perrow   : FFIP exact, per-row alphas               -- what we had
#   C_shared   : FFIP exact, ONE shared alpha             -- the fix
#   C_shared_reuse : shared alpha + ALPHA_REUSE gating    -- both exact opts
# Both optimizations are functionally exact (216/216 bit-exact), so combining
# them is not a fairness violation -- but whatever is chosen must then be applied
# to EVERY fairness-matrix point, not just the FFIP ones.
#
# Usage: csh -c "source ~/.cshrc; bash run_alpha_shared.sh [period] [effort]"

PERIOD="${1:-3.0}"
EFFORT="${2:-high}"
USE_PHYS=1

cd "$(dirname "$0")" || exit 1

CSV="alpha_shared_${PERIOD}ns.csv"
echo "point,top,mode,alpha_shared,alpha_reuse,period_ns,exit,verdict,slack_ps,cell_area_um2,net_area_um2,total_area_um2,cells,power_W" > "$CSV"

# name:top:mode:shared:reuse
POINTS="A_classic:baseline:0:0:0 C_perrow:ffip:1:0:0 C_shared:ffip:1:1:0 C_shared_reuse:ffip:1:1:1"

for SPEC in $POINTS; do
    NAME=$(echo "$SPEC" | cut -d: -f1)
    TOP=$(echo  "$SPEC" | cut -d: -f2)
    MODE=$(echo "$SPEC" | cut -d: -f3)
    SH=$(echo   "$SPEC" | cut -d: -f4)
    RU=$(echo   "$SPEC" | cut -d: -f5)
    TAG="as${NAME}"

    echo ""
    echo "###### ${NAME}  top=${TOP} mode=${MODE} shared=${SH} reuse=${RU} @${PERIOD}ns ######"
    # MODE TAG PERIOD PREADD CORR PHYS RETIME EFFORT XI ALPHA_REUSE
    #      TOP_KIND MULT_KIND MARLIN_LEVEL VCD_FILE ALPHA_SHARED
    bash run_genus.sh "$MODE" "$TAG" "$PERIOD" 0 0 "$USE_PHYS" 0 "$EFFORT" 0 "$RU" \
         "$TOP" 0 0 "" "$SH"
    st=$?

    RD="./reports_${TAG}_${PERIOD}ns_p0c0x0"
    verdict=$(grep -m1 -oE '^Path 1: (MET|VIOLATED)' "$RD/timing.rpt" 2>/dev/null | awk '{print $3}')
    slack=$(grep -m1 -oE '^Path 1: (MET|VIOLATED) \(-?[0-9]+ ps\)' "$RD/timing.rpt" 2>/dev/null \
            | grep -oE '\-?[0-9]+ ps' | grep -oE '\-?[0-9]+')
    # Top-level area row is named after the design, which differs per top.
    if [ "$TOP" = "baseline" ]; then TOPMOD=baseline_array; else TOPMOD=systolic_array; fi
    line=$(grep -E "^${TOPMOD}" "$RD/area.rpt" 2>/dev/null | head -1)
    cells=$(echo "$line"      | awk '{print $2}')
    cell_area=$(echo "$line"  | awk '{print $3}')
    net_area=$(echo "$line"   | awk '{print $4}')
    total_area=$(echo "$line" | awk '{print $5}')
    power=$(grep -E '^ *Subtotal' "$RD/power.rpt" 2>/dev/null | head -1 | awk '{print $5}')

    echo "${NAME},${TOP},${MODE},${SH},${RU},${PERIOD},${st},${verdict:-NA},${slack:-NA},${cell_area:-NA},${net_area:-NA},${total_area:-NA},${cells:-NA},${power:-NA}" >> "$CSV"
    echo "--> ${NAME} verdict=${verdict:-NA} slack=${slack:-NA}ps area=${total_area:-NA} power=${power:-NA}"
done

echo ""
echo "============ ALPHA_SHARED A-vs-C COMPLETE (${PERIOD}ns) ============"
cat "$CSV"
