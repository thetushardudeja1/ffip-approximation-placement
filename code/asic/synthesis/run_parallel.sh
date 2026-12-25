#!/bin/bash
# PARALLEL SYNTHESIS DRIVER -- runs N independent design points at once.
#
# WHY. A campaign is a set of completely independent Genus runs, so it is
# embarrassingly parallel. Raising max_cpus_per_server inside ONE run is the weak
# knob (elaboration, mapping and reporting are largely sequential, so 4->8 buys
# well under 2x); running several POINTS at once scales nearly linearly. Measured
# context: the server is a 32-thread Xeon Gold 6346 with ~18 threads free and 35
# logged-in users, and each Genus run takes ~4 threads.
#
# 🔴 THE TWO WAYS THIS GOES WRONG, both already experienced today:
#
#  1. INTERLEAVED WRITES. Two campaigns appending to one CSV produced rows that
#     were scraped while another run was mid-write. Here EVERY point writes its
#     OWN fragment file and the combined CSV is assembled only after all points
#     have finished. No shared file is ever appended to concurrently.
#
#  2. SHARED WORKING DIRECTORY. Concurrent Genus processes in one cwd collide
#     over the tool's own default command/journal files. Each point therefore
#     gets its own scratch dir (run_genus.sh's RUNDIR argument), which is also
#     why the tcl now takes an absolute RTL_DIR.
#
# ⚠️ LICENSES ARE THE REAL UNKNOWN. lmstat cannot query this server (it
# advertises itself as host `cadence-c2s`, which does not resolve from the shell;
# Genus itself connects by IP), so the number of concurrent Genus seats is NOT
# known. If seats run out, the extra points fail fast with a license error rather
# than corrupting anything -- this script detects that, and re-runs those points
# SERIALLY at the end. So the worst case is "no faster than before", not "wrong".
#
# ⚠️ DO NOT MIX RESULTS FROM DIFFERENT max_cpus_per_server SETTINGS inside one
# fairness matrix. Multi-CPU synthesis is not guaranteed bit-identical, so a few
# percent of area could be threading rather than design. This script does not
# change the thread count -- it only runs more points at once.
#
# SPEC FILE FORMAT: one point per line, holding the COMPLETE positional argument
# list for run_genus.sh (field 2 is the TAG and is used as the point name).
# Blank lines and lines starting with # are ignored. Passing args through
# verbatim means this driver never has to be updated when run_genus.sh gains a
# knob -- which is how the Fix B/C parameters got added without touching it.
#
# Usage:
#   csh -c "source ~/.cshrc; bash run_parallel.sh points.txt [MAXJOBS] [OUTCSV]"

SPEC="${1:?usage: run_parallel.sh <specfile> [maxjobs] [outcsv]}"
MAXJOBS="${2:-3}"
OUTCSV="${3:-parallel_results.csv}"

cd "$(dirname "$0")" || exit 1
SYNTH_DIR="$(pwd)"
FRAG_DIR="$SYNTH_DIR/par_frags"
mkdir -p "$FRAG_DIR"

if [ ! -f "$SPEC" ]; then
    echo "FATAL: spec file '$SPEC' not found"
    exit 1
fi

# ---------------------------------------------------------------------------
# Scrape one finished point into its own fragment file.
# ---------------------------------------------------------------------------
scrape_point() {
    local name="$1" ; shift
    local args="$*"
    # Positional args of run_genus.sh that determine the report directory name
    # and the top module: 3=PERIOD 4=PREADD 5=CORR 9=XI 11=TOP_KIND
    local period preadd corr xi topkind
    period=$(echo "$args" | awk '{print $3}')
    preadd=$(echo "$args" | awk '{print $4}')
    corr=$(echo "$args"   | awk '{print $5}')
    xi=$(echo "$args"     | awk '{print $9}')
    topkind=$(echo "$args"| awk '{print $11}')
    [ -z "$period" ]  && period=2.0
    [ -z "$preadd" ]  && preadd=0
    [ -z "$corr" ]    && corr=0
    [ -z "$xi" ]      && xi=0
    [ -z "$topkind" ] && topkind=ffip

    # The area line is keyed on the TOP MODULE, which differs per TOP_KIND.
    # Getting this wrong yields a silent NA rather than an error, which is how
    # run_fixes.sh's scraper would have failed on a baseff point.
    local top
    case "$topkind" in
        saff)     top="systolic_array_ff" ;;
        baseff)   top="baseline_array_ff" ;;
        baseline) top="baseline_array" ;;
        *)        top="systolic_array" ;;
    esac

    local rd="$SYNTH_DIR/par_${name}/reports_${name}_${period}ns_p${preadd}c${corr}x${xi}"
    local verdict slack line cells cell_area net_area total_area power
    verdict=$(grep -m1 -oE '^Path 1: (MET|VIOLATED)' "$rd/timing.rpt" 2>/dev/null | awk '{print $3}')
    slack=$(grep -m1 -oE '^Path 1: (MET|VIOLATED) \(-?[0-9]+ ps\)' "$rd/timing.rpt" 2>/dev/null \
            | grep -oE '\-?[0-9]+ ps' | grep -oE '\-?[0-9]+')
    line=$(grep -E "^${top}" "$rd/area.rpt" 2>/dev/null | head -1)
    cells=$(echo "$line"      | awk '{print $2}')
    cell_area=$(echo "$line"  | awk '{print $3}')
    net_area=$(echo "$line"   | awk '{print $4}')
    total_area=$(echo "$line" | awk '{print $5}')
    power=$(grep -E '^ *Subtotal' "$rd/power.rpt" 2>/dev/null | head -1 | awk '{print $5}')

    echo "${name},${top},${period},${EXIT_STATUS:-NA},${verdict:-NA},${slack:-NA},${cell_area:-NA},${net_area:-NA},${total_area:-NA},${cells:-NA},${power:-NA}" \
        > "$FRAG_DIR/${name}.csv"
}

# ---------------------------------------------------------------------------
# Run one point in its own scratch dir, then scrape it.
# ---------------------------------------------------------------------------
run_point() {
    local args="$*"
    local name
    name=$(echo "$args" | awk '{print $2}')
    local log="$SYNTH_DIR/par_${name}.out"

    # RUNDIR is run_genus.sh's 23rd positional argument, so the spec line must
    # supply all 22 before it. NO PADDING: an earlier draft padded short lines
    # with zeros, which would have silently written "0" into slot 14 (VCD_FILE)
    # and made Genus try to annotate a file named "0" -- a wrong-but-plausible
    # run, the worst failure mode. Demand the full line instead.
    local n
    n=$(echo "$args" | wc -w)
    if [ "$n" -ne 22 ]; then
        echo "FATAL: '${name}' has $n args, need exactly 22 (see run_genus.sh)" \
            | tee "$log"
        echo "${name},NA,NA,BAD_SPEC,NA,NA,NA,NA,NA,NA,NA" > "$FRAG_DIR/${name}.csv"
        return 0
    fi

    bash run_genus.sh $args "par_${name}" > "$log" 2>&1
    EXIT_STATUS=$?

    # A license shortage must be distinguishable from a design failure, or a
    # capacity problem gets written up as a broken point.
    #
    # 🔴 TWO GATES, both required. The first version matched the bare word
    # "license" and flagged EVERY run, because a healthy Genus start prints
    # "License Server: ..." and "Checking out license: Genus_Synthesis". All
    # three points of the first parallel campaign were declared licence-blocked
    # while sitting on complete, exit-0 report directories.
    #   (1) the run must actually have FAILED -- a successful run is never a
    #       licence failure, whatever its log says;
    #   (2) the message must be a FAILURE phrase, not routine checkout chatter.
    if [ "$EXIT_STATUS" -ne 0 ] && grep -qiE \
        'checkout failed|Unable to checkout|cannot connect to license|FLEXlm error|No such feature exists|lmgrd is not running' \
        "$log"; then
        echo "LICENSE" > "$FRAG_DIR/${name}.lic"
        echo "--> ${name}: LICENSE PROBLEM (will retry serially)"
        return 0
    fi
    scrape_point "$name" $args
    echo "--> ${name}: exit=${EXIT_STATUS} $(cut -d, -f5,9 "$FRAG_DIR/${name}.csv" 2>/dev/null)"
}

# ---------------------------------------------------------------------------
echo "=== parallel campaign: spec=$SPEC maxjobs=$MAXJOBS ==="
echo "=== started $(date) ==="

POINTS=0
while IFS= read -r line; do
    case "$line" in ''|\#*) continue ;; esac
    POINTS=$((POINTS + 1))

    # Block until a job slot frees up.
    while [ "$(jobs -rp | wc -l)" -ge "$MAXJOBS" ]; do sleep 10; done

    name=$(echo "$line" | awk '{print $2}')
    echo "###### launching ${name} ($(jobs -rp | wc -l) running) ######"
    run_point $line &
    # Stagger launches: simultaneous license checkouts are the most likely way
    # to trip a seat limit that sequential-ish starts would survive.
    sleep 15
done < "$SPEC"

wait
echo "=== all parallel points finished $(date) ==="

# ---------------------------------------------------------------------------
# Serial retry for anything that hit a license wall.
# ---------------------------------------------------------------------------
RETRIED=0
for licfile in "$FRAG_DIR"/*.lic; do
    [ -e "$licfile" ] || break
    name=$(basename "$licfile" .lic)
    spec=$(grep -E "^[^#]*[[:space:]]${name}[[:space:]]" "$SPEC" | head -1)
    [ -z "$spec" ] && continue
    echo "###### serial retry: ${name} ######"
    RETRIED=$((RETRIED + 1))
    run_point $spec
    rm -f "$licfile"
done
[ "$RETRIED" -gt 0 ] && echo "=== serially retried $RETRIED licence-blocked point(s) ==="

# ---------------------------------------------------------------------------
# Assemble the combined CSV only now that every writer has exited.
# ---------------------------------------------------------------------------
echo "point,top_module,period_ns,exit,verdict,slack_ps,cell_area_um2,net_area_um2,total_area_um2,cells,power_W" > "$OUTCSV"
while IFS= read -r line; do
    case "$line" in ''|\#*) continue ;; esac
    name=$(echo "$line" | awk '{print $2}')
    if [ -f "$FRAG_DIR/${name}.csv" ]; then
        cat "$FRAG_DIR/${name}.csv" >> "$OUTCSV"
    else
        echo "${name},NA,NA,NO_RESULT,NA,NA,NA,NA,NA,NA,NA" >> "$OUTCSV"
    fi
done < "$SPEC"

echo ""
echo "============ PARALLEL CAMPAIGN COMPLETE ($POINTS points) ============"
cat "$OUTCSV"
