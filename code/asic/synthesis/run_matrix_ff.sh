#!/bin/bash
# The main 16x16 designs at 4 ns: classical, FIP and FFIP, each exact and with the
# lower-part OR adder at sites D (L=2), E (L=8) and XI (L=8).
#
# All points use the same clock, effort and physical settings.
#
# The power columns of this run use RTL switching activity (no gate delays). The
# paper uses the later gate-level values in results/synth/gate_level_power.csv.
#
# Result: results/synth/matrix_ff_16x16.csv
# Usage: bash run_matrix_ff.sh [period_ns] [M] [K] [effort]

PERIOD="${1:-4.0}"
AM="${2:-16}"
AK="${3:-16}"
EFFORT="${4:-high}"
VCD_DIR="${5:-../vcd}"

cd "$(dirname "$0")" || exit 1

CSV="matrix_ff_${AM}x${AK}.csv"
echo "point,algebra,site,L,M,K,period_ns,exit,verdict,slack_ps,cell_area_um2,net_area_um2,total_area_um2,cells,activity,leakage_W,internal_W,switching_W,total_W" > "$CSV"

# name:topkind:mode:preadd:corr:xi
POINTS="\
A_classic:baseff:0:0:0:0 \
FIP_exact:saff:0:0:0:0 FIP_D_L2:saff:0:2:0:0 FIP_E_L8:saff:0:0:8:0 FIP_XI_L8:saff:0:0:0:8 \
FFIP_exact:saff:1:0:0:0 FFIP_D_L2:saff:1:2:0:0 FFIP_E_L8:saff:1:0:8:0 FFIP_XI_L8:saff:1:0:0:8"

for SPEC in $POINTS; do
    NAME=$(echo "$SPEC" | cut -d: -f1)
    TK=$(echo   "$SPEC" | cut -d: -f2)
    MODE=$(echo "$SPEC" | cut -d: -f3)
    PRE=$(echo  "$SPEC" | cut -d: -f4)
    COR=$(echo  "$SPEC" | cut -d: -f5)
    XI=$(echo   "$SPEC" | cut -d: -f6)

    if [ "$TK" = "baseff" ]; then
        TOPMOD=baseline_array_ff; ALG=classic
        VF="baff_classic_M${AM}K${AK}.vcd.gz"
        SF="stream_start_baff.txt"
    else
        TOPMOD=systolic_array_ff
        if [ "$MODE" = "0" ]; then ALG=FIP; else ALG=FFIP; fi
        VF="saff_$(echo $ALG | tr 'A-Z' 'a-z')_M${AM}K${AK}_p${PRE}c${COR}x${XI}.vcd.gz"
        SF="stream_start_saff_m${MODE}_p${PRE}c${COR}x${XI}.txt"
    fi
    SITE=exact; L=0
    [ "$PRE" != "0" ] && { SITE=D;  L=$PRE; }
    [ "$COR" != "0" ] && { SITE=E;  L=$COR; }
    [ "$XI"  != "0" ] && { SITE=XI; L=$XI; }

    VCD="${VCD_DIR}/${VF}"
    START=0
    ACT=vcd
    if [ ! -f "$VCD" ]; then
        echo "!! missing $VCD -- falling back to statistical for this point"
        VCD=""; ACT=statistical
    elif [ -f "${VCD_DIR}/${SF}" ]; then
        START=$(cat "${VCD_DIR}/${SF}")
    else
        echo "!! missing ${VCD_DIR}/${SF} -- refusing to measure the full dump"
        VCD=""; ACT=statistical
    fi
    TAG="mf${NAME}"

    echo ""
    echo "###### ${NAME} (${ALG} ${SITE} L=${L}) M=${AM} K=${AK} @${PERIOD}ns ######"
    bash run_genus.sh "$MODE" "$TAG" "$PERIOD" "$PRE" "$COR" 1 0 "$EFFORT" "$XI" 0 \
         "$TK" 0 0 "$VCD" 0 "$AM" "$AK" "$START"
    st=$?

    LOG="synth_${TAG}_${PERIOD}ns_p${PRE}c${COR}x${XI}.log"
    if [ "$ACT" = "vcd" ]; then
        if grep -q 'STIM-1010\|StimError' "$LOG" 2>/dev/null; then
            echo "!! VCD parse FAILED for ${NAME}"
            ACT=vcd_PARSE_FAILED
        elif ! grep -q 'ACTP-0001\|Activity propagation started' "$LOG" 2>/dev/null; then
            ACT=vcd_UNCONFIRMED
        fi
    fi

    RD="./reports_${TAG}_${PERIOD}ns_p${PRE}c${COR}x${XI}"
    verdict=$(grep -m1 -oE '^Path 1: (MET|VIOLATED)' "$RD/timing.rpt" 2>/dev/null | awk '{print $3}')
    slack=$(grep -m1 -oE '^Path 1: (MET|VIOLATED) \(-?[0-9]+ ps\)' "$RD/timing.rpt" 2>/dev/null \
            | grep -oE '\-?[0-9]+ ps' | grep -oE '\-?[0-9]+')
    line=$(grep -E "^${TOPMOD}" "$RD/area.rpt" 2>/dev/null | head -1)
    cells=$(echo "$line"      | awk '{print $2}')
    cell_area=$(echo "$line"  | awk '{print $3}')
    net_area=$(echo "$line"   | awk '{print $4}')
    total_area=$(echo "$line" | awk '{print $5}')
    p=$(grep -E '^ *Subtotal' "$RD/power.rpt" 2>/dev/null | head -1)
    leak=$(echo "$p"   | awk '{print $2}')
    intl=$(echo "$p"   | awk '{print $3}')
    switch=$(echo "$p" | awk '{print $4}')
    total=$(echo "$p"  | awk '{print $5}')

    echo "${NAME},${ALG},${SITE},${L},${AM},${AK},${PERIOD},${st},${verdict:-NA},${slack:-NA},${cell_area:-NA},${net_area:-NA},${total_area:-NA},${cells:-NA},${ACT},${leak:-NA},${intl:-NA},${switch:-NA},${total:-NA}" >> "$CSV"
    echo "--> ${NAME}: verdict=${verdict:-NA} slack=${slack:-NA}ps area=${total_area:-NA} power=${total:-NA} (${ACT})"
done

echo ""
echo "============ FREE-RUNNING FAIRNESS MATRIX COMPLETE ============"
cat "$CSV"
