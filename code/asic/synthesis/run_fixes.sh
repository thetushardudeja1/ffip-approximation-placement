#!/bin/bash
# PPA for Fix B (narrowed recurrence state) and Fix C (MARLIN inside FIP).
#
# FIX B -- attacks the register cost that is 99.6% of FFIP's area gap. Dropping T
# LSBs of the recurrence removes M*(K/2)*2*T flops; at M=16,K=16,T=4 that is 1024
# of FFIP's ~5286. Only sane with re-seeding bounding the integration window.
#
# FIX C -- the combination a literature search suggests is unclaimed: algebraic
# multiplier-COUNT reduction composed with approximate multipliers. Measured
# accuracy already favours it strongly (fip_plus_marlin.py): MARLIN inside FIP is
# 20-42% MORE accurate than the same level in a classic array, because FIP halves
# the number of independent error injections. So FIP can run a MORE aggressive
# level at the same accuracy, on top of its own -14.2% area / -18.8% power.
# Levels 8/26/32/47 match the point-B sweep so the two are directly comparable.
#
# Statistical activity only -- these are new configurations with no VCD yet, and
# MARLIN cannot be simulated locally (Icarus rejects its unpacked-array
# parameters). Area is the trustworthy column here; power is indicative and must
# be re-measured with VCD before it is quoted.
#
# Usage: csh -c "source ~/.cshrc; bash run_fixes.sh [period] [M] [K]"

PERIOD="${1:-4.0}"
AM="${2:-16}"
AK="${3:-16}"
EFFORT="${4:-high}"

cd "$(dirname "$0")" || exit 1

CSV="fixes_${AM}x${AK}.csv"
echo "point,fix,mode,trunc,mult_kind,marlin_level,exit,verdict,slack_ps,cell_area_um2,net_area_um2,total_area_um2,cells,power_W" > "$CSV"

# name:mode:trunc:multkind:level
POINTS="\
ref_FIP:0:0:0:0 ref_FFIP:1:0:0:0 \
B_trunc2:1:2:0:0 B_trunc4:1:4:0:0 B_trunc6:1:6:0:0 \
C_FIP_L8:0:0:1:8 C_FIP_L26:0:0:1:26 C_FIP_L32:0:0:1:32 C_FIP_L47:0:0:1:47"

for SPEC in $POINTS; do
    NAME=$(echo "$SPEC" | cut -d: -f1)
    MODE=$(echo "$SPEC" | cut -d: -f2)
    TR=$(echo   "$SPEC" | cut -d: -f3)
    MK=$(echo   "$SPEC" | cut -d: -f4)
    LV=$(echo   "$SPEC" | cut -d: -f5)
    case "$NAME" in
        ref_*) FIX=reference ;;
        B_*)   FIX=B_narrow_recurrence ;;
        C_*)   FIX=C_fip_plus_marlin ;;
    esac
    TAG="fx${NAME}"

    echo ""
    echo "###### ${NAME} (${FIX}) mode=${MODE} trunc=${TR} mult=${MK} lvl=${LV} ######"
    # run_genus.sh positional args, then the two new tcl vars via -execute below.
    bash run_genus.sh "$MODE" "$TAG" "$PERIOD" 0 0 1 0 "$EFFORT" 0 0 \
         saff 0 0 "" 0 "$AM" "$AK" 0 "$TR" "$MK" "$LV"
    st=$?

    RD="./reports_${TAG}_${PERIOD}ns_p0c0x0"
    verdict=$(grep -m1 -oE '^Path 1: (MET|VIOLATED)' "$RD/timing.rpt" 2>/dev/null | awk '{print $3}')
    slack=$(grep -m1 -oE '^Path 1: (MET|VIOLATED) \(-?[0-9]+ ps\)' "$RD/timing.rpt" 2>/dev/null \
            | grep -oE '\-?[0-9]+ ps' | grep -oE '\-?[0-9]+')
    line=$(grep -E '^systolic_array_ff' "$RD/area.rpt" 2>/dev/null | head -1)
    cells=$(echo "$line"      | awk '{print $2}')
    cell_area=$(echo "$line"  | awk '{print $3}')
    net_area=$(echo "$line"   | awk '{print $4}')
    total_area=$(echo "$line" | awk '{print $5}')
    power=$(grep -E '^ *Subtotal' "$RD/power.rpt" 2>/dev/null | head -1 | awk '{print $5}')

    echo "${NAME},${FIX},${MODE},${TR},${MK},${LV},${st},${verdict:-NA},${slack:-NA},${cell_area:-NA},${net_area:-NA},${total_area:-NA},${cells:-NA},${power:-NA}" >> "$CSV"
    echo "--> ${NAME} verdict=${verdict:-NA} area=${total_area:-NA} power=${power:-NA}"
done

echo ""
echo "============ FIX B / FIX C PPA COMPLETE ============"
cat "$CSV"
