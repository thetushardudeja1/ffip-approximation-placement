#!/bin/bash
# THE FAIR COMPARISON, at last: classic vs FIP vs FFIP at EQUAL THROUGHPUT.
#
# Every earlier area comparison in this project was invalid. The stop-and-wait
# arrays retire one output column every NUM_PE cycles, and NUM_PE is K/2 for the
# classic array but K/4 for FIP/FFIP -- so the restructured designs were doing
# the same work in HALF the cycles while being judged on raw area alone. At
# M=16,K=16 that made FFIP look 6.7% worse when, normalized by throughput, it was
# 1.87x better. The sign of the headline depended on the omission.
#
# baseline_array_ff.sv / systolic_array_ff.sv fix this at the source: both are
# fully pipelined and retire ONE COLUMN PER CYCLE (verified bit-exact with an
# explicit retire-rate assertion -- 576/576 at M=16,K=16 for all three variants).
# With throughput equal, raw area IS the fair comparison.
#
# Latencies differ (classic 9, FIP 6, FFIP 7 at M=16,K=16) but latency is not
# throughput; pipeline depth costs a few cycles of fill once per run, not per
# column. Report it, do not normalize by it.
#
# Run at 4.0 ns (non-binding) per the standing methodology rule: at a binding
# clock, area becomes a function of timing pressure rather than of the algebra.
#
# Usage: csh -c "source ~/.cshrc; bash run_freerunning.sh [period] [effort]"

PERIOD="${1:-4.0}"
EFFORT="${2:-high}"
USE_PHYS=1

cd "$(dirname "$0")" || exit 1

CSV="freerunning_${PERIOD}ns.csv"
echo "point,algebra,M,K,period_ns,exit,verdict,slack_ps,cell_area_um2,net_area_um2,total_area_um2,cells,power_W" > "$CSV"

# name:topkind:mode:M:K
POINTS="\
A_m3k8:baseff:0:3:8 FIP_m3k8:saff:0:3:8 FFIP_m3k8:saff:1:3:8 \
A_m8k16:baseff:0:8:16 FIP_m8k16:saff:0:8:16 FFIP_m8k16:saff:1:8:16 \
A_m16k16:baseff:0:16:16 FIP_m16k16:saff:0:16:16 FFIP_m16k16:saff:1:16:16"

for SPEC in $POINTS; do
    NAME=$(echo "$SPEC" | cut -d: -f1)
    TK=$(echo   "$SPEC" | cut -d: -f2)
    MODE=$(echo "$SPEC" | cut -d: -f3)
    AM=$(echo   "$SPEC" | cut -d: -f4)
    AK=$(echo   "$SPEC" | cut -d: -f5)
    if [ "$TK" = "baseff" ]; then ALG=classic; TOPMOD=baseline_array_ff;
    elif [ "$MODE" = "0" ]; then ALG=FIP; TOPMOD=systolic_array_ff;
    else ALG=FFIP; TOPMOD=systolic_array_ff; fi
    TAG="fr${NAME}"

    echo ""
    echo "###### ${NAME}  ${ALG} M=${AM} K=${AK} @${PERIOD}ns ######"
    bash run_genus.sh "$MODE" "$TAG" "$PERIOD" 0 0 "$USE_PHYS" 0 "$EFFORT" 0 0 \
         "$TK" 0 0 "" 0 "$AM" "$AK"
    st=$?

    RD="./reports_${TAG}_${PERIOD}ns_p0c0x0"
    verdict=$(grep -m1 -oE '^Path 1: (MET|VIOLATED)' "$RD/timing.rpt" 2>/dev/null | awk '{print $3}')
    slack=$(grep -m1 -oE '^Path 1: (MET|VIOLATED) \(-?[0-9]+ ps\)' "$RD/timing.rpt" 2>/dev/null \
            | grep -oE '\-?[0-9]+ ps' | grep -oE '\-?[0-9]+')
    line=$(grep -E "^${TOPMOD}" "$RD/area.rpt" 2>/dev/null | head -1)
    cells=$(echo "$line"      | awk '{print $2}')
    cell_area=$(echo "$line"  | awk '{print $3}')
    net_area=$(echo "$line"   | awk '{print $4}')
    total_area=$(echo "$line" | awk '{print $5}')
    power=$(grep -E '^ *Subtotal' "$RD/power.rpt" 2>/dev/null | head -1 | awk '{print $5}')

    echo "${NAME},${ALG},${AM},${AK},${PERIOD},${st},${verdict:-NA},${slack:-NA},${cell_area:-NA},${net_area:-NA},${total_area:-NA},${cells:-NA},${power:-NA}" >> "$CSV"
    echo "--> ${NAME} (${ALG}) verdict=${verdict:-NA} slack=${slack:-NA}ps area=${total_area:-NA} power=${power:-NA}"
done

echo ""
echo "============ FREE-RUNNING (EQUAL THROUGHPUT) COMPLETE ============"
cat "$CSV"
