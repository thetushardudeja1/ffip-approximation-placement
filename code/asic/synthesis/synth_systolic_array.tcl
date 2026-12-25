# Genus synthesis script — baseline FFIP systolic_array, 28nm FD-SOI (c28fdsoi).
# First PPA de-risk run (plan Wk 5-6 milestone).
#
# Every command here was checked against the Genus 21.1 manuals ON THE SERVER
# rather than written from memory,
# after two runs failed on guessed syntax. Sources:
#   genus_start/rc_flow.html   — the canonical generic flow (set_db / read_hdl /
#                                elaborate / read_sdc / syn_generic / syn_map /
#                                report_* / write_*)
#   genus_comref/synthesis.html — elaborate -parameters exact syntax
#   genus_comref/analysis.html  — check_design / report_timing option lists
#   genus -help                 — invocation flags (see run_genus.sh)
#
# INVOKE VIA run_genus.sh (NOT bare `genus -files ...`): without -batch, Genus
# drops to an INTERACTIVE PROMPT after processing the file — including after a
# script error — and hangs forever when stdin is not a terminal. That is exactly
# what stalled the 2026-07-24 run for 33 minutes at ~0% CPU.
#
# Usage (on server, from code/asic/synthesis/):
#   ./run_genus.sh 1 ffip      # MODE=1 (FFIP)
#   ./run_genus.sh 0 fip       # MODE=0 (FIP)

# ---------------------------------------------------------------------------
# 0. Setup. MODE_PARAM / DESIGN_TAG are injected by run_genus.sh via -execute,
#    so one script covers every fairness-matrix variant. Defaults let the script
#    still run standalone.
# ---------------------------------------------------------------------------
if {![info exists MODE_PARAM]}  { set MODE_PARAM 1 }
if {![info exists DESIGN_TAG]}   { set DESIGN_TAG "ffip" }
if {![info exists CLK_PERIOD]}   { set CLK_PERIOD 2.0 }   ;# ns
# Fairness-matrix approximation sites (see mac_lane.sv):
#   A exact : 0 / 0     D wrong : L / 0     E right : 0 / L
if {![info exists PREADD_APPROX]} { set PREADD_APPROX 0 }
if {![info exists CORR_APPROX]}   { set CORR_APPROX 0 }
if {![info exists XI_APPROX]}     { set XI_APPROX 0 }
# Power optimization: compute each row's alpha once and hold it (see
# systolic_array.sv). Functionally exact -- verified 216/216 bit-exact -- so it
# is orthogonal to the approximation sites and can be held fixed across the
# fairness matrix.
if {![info exists ALPHA_REUSE_P]}  { set ALPHA_REUSE_P 0 }
# ALPHA_SHARED: one time-multiplexed alpha unit instead of M replicas. This is an
# AREA optimization and the one that decides whether FFIP can beat a classic
# array at all -- with per-row alpha units FFIP needs M*K + K/2 multipliers vs
# the classic array's M*K, i.e. more, at every M and K. Sharing makes it
# M*K/2 + K. Functionally exact (verified 216/216 bit-exact), so like
# ALPHA_REUSE it is orthogonal to the approximation sites and must be held
# IDENTICAL across all fairness-matrix points.
if {![info exists ALPHA_SHARED_P]} { set ALPHA_SHARED_P 0 }
# Array dimensions. These matter for the A-vs-C question far more than any
# approximation knob: FFIP's alpha/beta units are O(K) FIXED cost while the main
# datapath is O(M*K), so the algebra's advantage only appears once M is large
# enough to amortize them (see code/golden_model/area_model.py). At M=3, K=8 the
# fixed costs dominate and FFIP cannot win at any approximation setting.
# K must be a multiple of 4 -- mac_lane and correction_term_unit both chain K/4
# registered PEs.
# Fix B (narrow the FFIP recurrence state) and Fix C (MARLIN multipliers inside
# the restructured PE). Both default OFF so every earlier configuration is
# reproduced bit-for-bit.
if {![info exists RECUR_TRUNC_P]}   { set RECUR_TRUNC_P 0 }
if {![info exists PE_MULT_KIND]}    { set PE_MULT_KIND 0 }
if {![info exists PE_MARLIN_LEVEL]} { set PE_MARLIN_LEVEL 0 }
# Fix D groundwork. PREADD_BYPASS_P=1 builds a functionally WRONG array with the
# pre-adders removed but the operand width held at X_WIDTH, so
# area(FIP) - area(bypass) is an exact upper bound on what fused add-multiply
# (direct Booth recoding of the sum) could recover. Area comparison only.
if {![info exists PREADD_BYPASS_P]}  { set PREADD_BYPASS_P 0 }
if {![info exists ARR_M]} { set ARR_M 3 }
if {![info exists ARR_K]} { set ARR_K 8 }
if {[expr {$ARR_K % 4}] != 0} {
    error "ARR_K must be a multiple of 4 (K/4 chained PEs); got $ARR_K"
}
# Physical (LEF/PLE) and optimization controls. USE_PHYSICAL defaults ON because
# the wireload-only numbers are not defensible; RETIME defaults OFF because it
# moves registers and complicates later Conformal LEC.
if {![info exists USE_PHYSICAL]}  { set USE_PHYSICAL 1 }
if {![info exists RETIME]}        { set RETIME 0 }
if {![info exists EFFORT]}        { set EFFORT "high" }

# ⚠️ FAIRNESS RULE: every knob above except MODE_PARAM/PREADD_APPROX/CORR_APPROX
# must be IDENTICAL across all fairness-matrix points. Tuning effort or physical
# settings for one design point and not the others would manufacture a result;
# the whole argument of the paper is that PLACEMENT is the only difference.

# TOP_KIND selects WHICH design is being built, because the fairness matrix spans
# two different top modules:
#   "ffip"     -> systolic_array  (restructured algebra; points C/D/E/XI, and
#                                  MODE=0 gives the FIP variant)
#   "baseline" -> baseline_array  (classic non-restructured array; point A with
#                                  MULT_KIND=0, point B with MULT_KIND=1 + MARLIN)
# Point A vs C is the ONLY comparison that measures FFIP's algebraic gain itself,
# and it was unmeasurable until baseline_array existed -- every earlier "point A"
# in this project was really point C (exact MODE=0 is FIP, already restructured).
if {![info exists TOP_KIND]}     { set TOP_KIND "ffip" }
# Baseline-only knobs. MARLIN_LEVEL is MARLIN's OWN level numbering (0 = exact,
# 255 = max approximation); mult_unit.sv complements it into appr_mask, matching
# their characterization testbench. Level 32 is the iso-accuracy point against
# D_L2/E_L8/XI_L8 (RMSE 160.1 vs 163.0/102.8/120.3) -- see
# code/golden_model/point_b_error.py.
if {![info exists MULT_KIND]}    { set MULT_KIND 0 }
if {![info exists MARLIN_LEVEL]} { set MARLIN_LEVEL 0 }

#   "baseff"   -> baseline_array_ff  (classic, FREE-RUNNING: 1 column/cycle)
#   "saff"     -> systolic_array_ff  (FIP/FFIP, FREE-RUNNING: 1 column/cycle)
# The _ff variants are the only ones valid for cross-algebra area comparison --
# the stop-and-wait tops retire a column every K/2 (classic) vs K/4 (FIP/FFIP)
# cycles, so comparing their areas compares designs of different throughput.
if {$TOP_KIND eq "baseline"} {
    set DESIGN baseline_array
} elseif {$TOP_KIND eq "baseff"} {
    set DESIGN baseline_array_ff
} elseif {$TOP_KIND eq "saff"} {
    set DESIGN systolic_array_ff
} else {
    set DESIGN systolic_array
}
# Overridable so parallel runs can execute from their own scratch directory
# (see run_parallel.sh). Concurrent Genus processes sharing one working
# directory would fight over Genus's own default command/temp files, so each
# parallel point gets its own cwd and is handed an ABSOLUTE path to the RTL.
# Default keeps every existing serial script working unchanged.
if {[info exists RTL_DIR_IN] && $RTL_DIR_IN ne ""} {
    set RTL_DIR $RTL_DIR_IN
} else {
    set RTL_DIR "../../rtl"
}
# Period AND approximation config are in the directory name so a sweep never
# overwrites its own points — each distinct configuration keeps its own reports
# and netlist.
set RUN_TAG    "${DESIGN_TAG}_${CLK_PERIOD}ns_p${PREADD_APPROX}c${CORR_APPROX}x${XI_APPROX}"
# ⚠️ Any scraper that reads these directories must build the SAME string. A
# missing suffix here (the xi site, when it was added) silently produced an
# all-NA sweep table from runs that had all succeeded. See sweep_fmax.sh.
set REPORT_DIR "./reports_${RUN_TAG}"
set OUT_DIR    "./outputs_${RUN_TAG}"

file mkdir $REPORT_DIR
file mkdir $OUT_DIR

set_db max_cpus_per_server 4

# ---------------------------------------------------------------------------
# 1. Library setup.
#    The foundry kit is confidential and is not part of this repository.
#    Set these environment variables to your own installation first:
#      PDK_CELLS  standard-cell kit root (contains libs/, LEF/, behaviour/)
#      PDK_TECH   technology kit root (contains LEF/, QRC_TECHFILE/)
#      LIB_NAME   base name of the cell library (LEF and Verilog file name)
#      LIB_TT     file name of the typical-corner .lib
# ---------------------------------------------------------------------------
set PDK_ROOT "$::env(PDK_CELLS)"
set LIB_TT   "$PDK_ROOT/libs/$::env(LIB_TT)"
set LEF_CORE "$PDK_ROOT/LEF/$::env(LIB_NAME).lef"   ;# for later Innovus P&R

# Use the read_libs COMMAND, not the `set_db library` attribute. Both load the
# same .lib, but Genus tracks an initialization state machine
#   uninitialized -> timing_initialized -> physical_initialized -> ...
# and only read_libs/read_mmmc advances it to timing_initialized. With
# `set_db library` the state stays `uninitialized` and read_physical fails with
#   [TUI-340] Cannot perform initialization step 'physical_initialized'
#             from current state 'uninitialized'
# which is exactly how the first physical-mode attempt died. Used in BOTH
# branches so that enabling LEF is the ONLY difference between the physical and
# wireload runs — otherwise the comparison would be confounded.
read_libs $LIB_TT

# --- Physical libraries (LEF) -> Physical Layout Estimators -------------------
# Without this, interconnect_mode stays at its "wireload" default and, with this
# kit's wl_zero model, Net Area reports as 0.000 and timing carries NO wire
# delay -- i.e. interconnect is entirely unmodelled and the numbers are not
# publishable. Reading LEF sets interconnect_mode to `ple` AUTOMATICALLY (per
# genus_attref/physical.html), so Genus uses physical estimates instead.
#
# Order matters: "If -lefs option is used, the technology LEF must be first
# specified" (genus_comref/physical.html), and read_physical must come AFTER
# read_libs/set_db library.
#
# NOTE: in ple mode "the cell area defined in the LEF will be used in place of
# those in the timing library (.lib) area" -- so AREA NUMBERS WILL CHANGE
# relative to the earlier wireload-only run. That is a correction, not a
# regression; do not compare across the two settings.
set TECHKIT "$::env(PDK_TECH)"
if {$USE_PHYSICAL} {
    read_physical -lefs [list \
        "$TECHKIT/LEF/technology.lef" \
        "$TECHKIT/LEF/sites.lef" \
        "$LEF_CORE" \
    ]
    puts "=== physical: LEF loaded, interconnect_mode = [get_db interconnect_mode] ==="
} else {
    puts "=== physical: DISABLED — wireload mode, interconnect unmodelled ==="
}

# ---------------------------------------------------------------------------
# 2. Read + elaborate RTL
# ---------------------------------------------------------------------------
set_db hdl_search_path $RTL_DIR

# 🔴 MARLIN IS THREE FILES, NOT ONE. mul_9x9_signed_bw.sv instantiates HA and FA
# (its Dadda-tree reduction cells), which their repo ships as separate files.
# Reading only the top file made Genus BLACK-BOX both -- a WARNING, not an error,
# so -abort_on_error sailed straight past it and every point-B and Fix-C area and
# power number was measured on a netlist with the entire reduction tree MISSING.
# Same failure class as the STIM-1010 VCD no-op: a non-fatal diagnostic silently
# corrupting a headline result. The blackbox guard after elaboration below is the
# durable fix; this list is the immediate one. Leaf cells first so a resolution
# problem shows up as a read error rather than as a late unresolved reference.
set MARLIN_SRCS [list \
    $RTL_DIR/marlin/HA.sv \
    $RTL_DIR/marlin/FA.sv \
    $RTL_DIR/marlin/mul_9x9_signed_bw.sv \
]

if {$TOP_KIND eq "baseff"} {
    read_hdl -sv [concat $MARLIN_SRCS [list \
        $RTL_DIR/mult_unit.sv \
        $RTL_DIR/baseline_pe.sv \
        $RTL_DIR/baseline_array_ff.sv \
    ]]
} elseif {$TOP_KIND eq "saff"} {
    # MARLIN + mult_unit are read unconditionally: pe.sv's KIND=0 branch simply
    # does not instantiate them, and a false generate branch costs nothing, so
    # the exact and Fix-C builds differ ONLY by parameters.
    read_hdl -sv [concat $MARLIN_SRCS [list \
        $RTL_DIR/mult_unit.sv \
        $RTL_DIR/pe.sv \
        $RTL_DIR/approx_adder.sv \
        $RTL_DIR/preadder.sv \
        $RTL_DIR/correction_unit.sv \
        $RTL_DIR/correction_term_unit.sv \
        $RTL_DIR/systolic_array_ff.sv \
    ]]
} elseif {$TOP_KIND eq "baseline"} {
    # MARLIN's multiplier is read UNMODIFIED from their repo (synced to
    # rtl/marlin/), so the paper can say the published operator was used
    # as-is. It is read even for point A -- mult_unit.sv's KIND=0 branch simply
    # does not instantiate it, and a generate-false branch costs nothing, while
    # keeping one file list means A and B differ ONLY by parameters.
    read_hdl -sv [concat $MARLIN_SRCS [list \
        $RTL_DIR/mult_unit.sv \
        $RTL_DIR/baseline_pe.sv \
        $RTL_DIR/accumulator.sv \
        $RTL_DIR/baseline_array.sv \
    ]]
} else {
    read_hdl -sv [list \
        $RTL_DIR/pe.sv \
        $RTL_DIR/approx_adder.sv \
        $RTL_DIR/preadder.sv \
        $RTL_DIR/correction_unit.sv \
        $RTL_DIR/accumulator.sv \
        $RTL_DIR/correction_term_unit.sv \
        $RTL_DIR/mac_lane.sv \
        $RTL_DIR/systolic_array.sv \
    ]
}

# -parameters takes a Tcl list of {name value} PAIRS. The doubled braces are
# required: `-parameters {MODE 1}` is read POSITIONALLY (first param := the
# symbol MODE -> "Reference to undeclared variable"), which is precisely how the
# 2026-07-24 run failed. Ref: genus_comref/synthesis.html, "elaborate".
# Built with [list [list NAME $VAR] ...] rather than literal braces so the
# values actually vary per run — a hardcoded literal would silently synthesize
# one configuration no matter what the launcher asked for.
if {$TOP_KIND eq "saff"} {
    # Free-running restructured array: no ALPHA_* knobs -- alpha sharing is
    # unconditional here (there is no reason to build M replicas of a value
    # computed once per row) and ALPHA_REUSE was measured to be a net loss.
    elaborate -parameters [list \
        [list MODE               $MODE_PARAM] \
        [list M                  $ARR_M] \
        [list K                  $ARR_K] \
        [list PREADD_APPROX_BITS $PREADD_APPROX] \
        [list CORR_APPROX_BITS   $CORR_APPROX] \
        [list XI_APPROX_BITS     $XI_APPROX] \
        [list RECUR_TRUNC        $RECUR_TRUNC_P] \
        [list MULT_KIND          $PE_MULT_KIND] \
        [list MARLIN_LEVEL       $PE_MARLIN_LEVEL] \
        [list PREADD_BYPASS      $PREADD_BYPASS_P] \
    ] $DESIGN
    puts "=== elaborated $DESIGN M=$ARR_M K=$ARR_K MODE=$MODE_PARAM preadd=$PREADD_APPROX corr=$CORR_APPROX xi=$XI_APPROX trunc=$RECUR_TRUNC_P mult_kind=$PE_MULT_KIND marlin=$PE_MARLIN_LEVEL bypass=$PREADD_BYPASS_P (free-running) ==="
    if {$PREADD_BYPASS_P != 0} {
        puts "### WARNING: PREADD_BYPASS build -- ARITHMETIC IS WRONG."
        puts "### Area comparison only; never quote as a design point."
    }
} elseif {$TOP_KIND eq "baseff" || $TOP_KIND eq "baseline"} {
    elaborate -parameters [list \
        [list M            $ARR_M] \
        [list K            $ARR_K] \
        [list MULT_KIND    $MULT_KIND] \
        [list MARLIN_LEVEL $MARLIN_LEVEL] \
    ] $DESIGN
    puts "=== elaborated $DESIGN M=$ARR_M K=$ARR_K mult_kind=$MULT_KIND marlin_level=$MARLIN_LEVEL ==="
} else {
    elaborate -parameters [list \
        [list MODE               $MODE_PARAM] \
        [list M                  $ARR_M] \
        [list K                  $ARR_K] \
        [list PREADD_APPROX_BITS $PREADD_APPROX] \
        [list CORR_APPROX_BITS   $CORR_APPROX] \
        [list XI_APPROX_BITS     $XI_APPROX] \
        [list ALPHA_REUSE        $ALPHA_REUSE_P] \
        [list ALPHA_SHARED       $ALPHA_SHARED_P] \
    ] $DESIGN
    puts "=== elaborated $DESIGN M=$ARR_M K=$ARR_K MODE=$MODE_PARAM preadd=$PREADD_APPROX corr=$CORR_APPROX xi=$XI_APPROX alpha_reuse=$ALPHA_REUSE_P alpha_shared=$ALPHA_SHARED_P ==="
}

# Catch unresolved refs before spending time on synthesis.
check_design -unresolved > ${REPORT_DIR}/check_design_pre_synth.rpt

# 🔴 HARD GUARD: an unresolved reference must KILL the run, not warn.
#
# Genus reports a missing module as CDFG-428 "a blackbox was created" -- a
# WARNING. -abort_on_error does not fire on warnings, so the flow proceeded, met
# timing, and reported area and power for a netlist that was missing MARLIN's
# ENTIRE Dadda reduction tree (HA and FA live in separate files in their repo and
# were never read). Timing MET, exit status 0, plausible-looking numbers, wrong
# design. Nothing downstream could have detected it.
#
# The lesson is the same one the VCD provenance stamp taught: a diagnostic that
# is merely printed is a diagnostic that will be missed. Anything that
# invalidates a headline number has to stop the run.
# Two independent detectors, because a guard that silently fails to detect is
# worse than no guard. (1) the attribute query, wrapped in catch so a syntax
# difference between Genus versions degrades to "unknown" rather than aborting
# the script for the wrong reason; (2) a text scan of check_design's own report,
# which does not depend on any attribute name.
set _n_bbox -1
if {[catch {
    set _n_bbox [llength [get_db insts -if {.is_black_box == true}]]
} _err]} {
    puts "NOTE: black-box attribute query unavailable ($_err); using report scan."
}

# The report scan looks for the POSITIVE all-clear, not for problem keywords.
# Keyword matching failed here on the first try: check_design's own section
# heading is literally "Unresolved References & Empty Modules", so every clean
# report contained the word and the guard killed a perfectly good run. Requiring
# the two explicit "No ..." lines also fails safe if the report is empty, absent,
# or reformatted by a future tool version -- whereas a keyword scan would call
# any of those clean.
set _rpt_txt ""
if {[file exists ${REPORT_DIR}/check_design_pre_synth.rpt]} {
    set _fh [open ${REPORT_DIR}/check_design_pre_synth.rpt r]
    set _rpt_txt [read $_fh]
    close $_fh
}
set _clean_unres [regexp {No unresolved references} $_rpt_txt]
set _clean_empty [regexp {No empty modules} $_rpt_txt]

if {$_n_bbox > 0 || !$_clean_unres || !$_clean_empty} {
    puts "FATAL: unresolved/black-boxed module(s) -- the netlist is INCOMPLETE."
    puts "   attribute query : $_n_bbox black-box instance(s)"
    puts "   'No unresolved references' present: $_clean_unres"
    puts "   'No empty modules' present        : $_clean_empty"
    puts "---- check_design report ----"
    puts $_rpt_txt
    puts "Every area/power number from this run would be measured on a design"
    puts "with those modules MISSING. Read the missing HDL and re-run."
    exit 1
}
puts "=== black-box check: clean (0 black boxes, 0 unresolved, 0 empty) ==="

# ---------------------------------------------------------------------------
# 3. Constraints.
#    Generated per-run rather than read from the static constraints.sdc, so the
#    clock period can be swept for a real Fmax search. The generated file is
#    kept on disk (constraints_gen_<tag>_<period>.sdc) so every reported number
#    has its exact constraints reproducible alongside it.
#
#    I/O delay is held at 20% OF THE PERIOD, not a fixed 0.4 ns. This matters:
#    the critical path is input->register, so a fixed I/O budget would consume a
#    growing fraction of a shrinking period and make tighter targets fail for
#    reasons that have nothing to do with the logic. Proportional budget keeps
#    the sweep self-consistent.
# ---------------------------------------------------------------------------
set SDC_FILE "./constraints_gen_${DESIGN_TAG}_${CLK_PERIOD}ns.sdc"
set io_delay [expr {0.2 * $CLK_PERIOD}]
set fh [open $SDC_FILE w]
puts $fh "# AUTO-GENERATED by synth_systolic_array.tcl — do not hand-edit."
puts $fh "# period ${CLK_PERIOD} ns, I/O delay ${io_delay} ns (20% of period)"
puts $fh "create_clock -name clk -period ${CLK_PERIOD} \[get_ports clk\]"
puts $fh "set_input_delay ${io_delay} -clock clk \[remove_from_collection \[all_inputs\] \[get_ports clk\]\]"
puts $fh "set_output_delay ${io_delay} -clock clk \[all_outputs\]"
puts $fh "set_clock_uncertainty 0.1 \[get_clocks clk\]"
puts $fh "set_false_path -from \[get_ports resetn\]"
close $fh

read_sdc $SDC_FILE
puts "=== constraints: period=${CLK_PERIOD}ns io_delay=${io_delay}ns ($SDC_FILE) ==="

# ---------------------------------------------------------------------------
# 4. Synthesize
# ---------------------------------------------------------------------------
# Emit buffers/inverters instead of `assign` statements. The first run left 24
# assigns in the netlist; those are legal but awkward for downstream P&R and LEC.
set_db remove_assigns true

# retime is a DESIGN attribute and must be set after elaborate but before
# syn_generic (genus_attref/synthesis.html). Off by default: it relocates
# registers across combinational logic, which is functionally safe but makes
# Conformal LEC harder to set up — enable deliberately, and then for EVERY
# fairness-matrix point, never just one.
if {$RETIME} {
    set_db [current_design] .retime true
    puts "=== retiming ENABLED ==="
}

# ---------------------------------------------------------------------------
# 4a. Switching activity from real simulation (optional but strongly preferred)
# ---------------------------------------------------------------------------
# Without this, every power number is Genus's DEFAULT STATISTICAL activity --
# fine for a rough ordering, useless for any claim whose mechanism IS activity.
# Concretely: the ALPHA_REUSE optimization works by making the alpha-compute
# logic stop toggling after column 0, and default estimation cannot know that,
# so its -44% power figure had to be re-measured against simulated activity
# before it could be quoted.
#
# Placement in the flow follows the documented RTL power-analysis template
# (genus_lowpower_legacy/poweranalysis.html, Example 5-1): read_hdl -> elaborate
# -> constraints -> annotate activity -> syn_generic -> report power. The manual
# also warns not to run anything that RENAMES design objects before annotating,
# since the VCD is matched by name -- which is why this sits before syn_generic
# rather than after mapping.
#
# ⚠️ THE VCD'S CLOCK MUST MATCH $CLK_PERIOD. Activity is toggles per unit TIME,
# so a VCD captured at 10 ns against a 2.0 ns constraint understates every
# toggle rate by 5x. The generator (run_systolic_array.py --vcd --clk-ns) takes
# the period as an argument for exactly this reason. read_vcd does offer
# -scale_to_sdc_frequency, but capturing at the right period is unambiguous and
# leaves nothing to interpret.
if {[info exists VCD_FILE] && $VCD_FILE ne ""} {
    if {![file exists $VCD_FILE]} {
        error "VCD_FILE '$VCD_FILE' does not exist -- refusing to silently fall\
               back to statistical activity, which is what this is meant to replace."
    }
    # -static: compute per-net/pin switching activity over the window and
    # annotate it as assertions (the default mode, stated explicitly so the
    # intent is readable).
    #
    # ⚠️ -start_time EXCLUDES THE IDLE PROLOGUE, and without it the comparison
    # between algebras is invalid. The restructured designs need an alpha
    # prologue during which en=0 and nothing toggles; the classic array has no
    # such phase. Since activity is toggles per unit TIME, including those idle
    # cycles depresses whichever design has more of them -- measured directly:
    # FIP appeared to use 66% less power than the classic array purely because
    # ~80% of its dump was prologue. VCD_START_PS comes from the testbench, which
    # records its own streaming start (stream_start_*.txt), so this can never
    # drift from a hand-computed cycle count.
    if {[info exists VCD_START_PS] && $VCD_START_PS > 0} {
        read_vcd -static -vcd_scope $DESIGN -start_time $VCD_START_PS $VCD_FILE
        puts "=== annotated activity from $VCD_FILE (scope $DESIGN,\
              window starts ${VCD_START_PS} ps) ==="
        set POWER_SRC "vcd:[file tail $VCD_FILE]@${VCD_START_PS}ps"
    } else {
        read_vcd -static -vcd_scope $DESIGN $VCD_FILE
        puts "=== annotated activity from $VCD_FILE (scope $DESIGN, FULL dump --\
              includes any idle prologue) ==="
        set POWER_SRC "vcd:[file tail $VCD_FILE]:fullwindow"
    }
} else {
    puts "=== NO VCD: power will use Genus default statistical activity ==="
    set POWER_SRC "statistical"
}

# DIAGNOSTIC: does Genus already fuse FIP's pre-adder into the multiplier tree?
#
# This decides whether Fix D (a hand-built fused add-multiply) is an unexploited
# opportunity or a re-run of an optimization the tool already evaluated. We know
# Genus does this class of merging: halving the multiplier COUNT bought only
# ~2.5% of arithmetic area because it already merges the classic PE's two
# multiplies AND its chain accumulate into a single CSA tree.
#
# By default Genus ungroups hierarchy for optimization, which destroys the
# module boundaries we need to look at -- so the answer is invisible in every
# run so far. With PRESERVE_HIER=1 the boundaries survive and the pre-adder's
# cell composition can be read directly:
#   * adder-like cells (FA/HA/prefix) inside preadder  -> NOT fused, Fix D open
#   * pre-adder dissolved into compressor cells        -> already fused, Fix D moot
#
# ⚠️ Keeping hierarchy CHANGES THE RESULT -- it blocks cross-boundary
# optimization, so areas from this run are NOT comparable with the campaign
# numbers and must never be quoted alongside them. This mode is for reading
# structure, not for measuring PPA.
if {[info exists PRESERVE_HIER] && $PRESERVE_HIER} {
    set_db auto_ungroup none
    puts "=== PRESERVE_HIER: auto_ungroup none -- structural probe, areas NOT"
    puts "=== comparable with campaign runs (cross-boundary opt is blocked) ==="
}

set_db syn_generic_effort $EFFORT
syn_generic

set_db syn_map_effort $EFFORT
syn_map

set_db syn_opt_effort $EFFORT
syn_opt

# ---------------------------------------------------------------------------
# 5. Reports — the actual C3 evidence
# ---------------------------------------------------------------------------
# With LEF loaded, report_gates still uses the .lib cell areas unless told
# otherwise, which would disagree with report_qor/report_utilization
# (genus_comref/analysis.html, report_gates). Make every report use one source.
if {$USE_PHYSICAL} { set_db use_area_from_lef true }

report_area                  > ${REPORT_DIR}/area.rpt
report_gates                 > ${REPORT_DIR}/gates.rpt

# Structural evidence for the pre-adder-fusion question (see PRESERVE_HIER).
if {[info exists PRESERVE_HIER] && $PRESERVE_HIER} {
    # Hierarchical area: shows whether preadder instances still exist at all.
    if {[catch {report_area -depth 20 > ${REPORT_DIR}/area_hier.rpt} _e]} {
        puts "NOTE: report_area -depth unavailable ($_e)"
        catch {report_area -hierarchical > ${REPORT_DIR}/area_hier.rpt}
    }
    # Cell composition INSIDE one pre-adder instance. If Genus left the adder
    # alone this is a run of full/half adders or prefix cells; if it fused the
    # add into the multiply, the adder cells are gone.
    set _fh [open ${REPORT_DIR}/preadder_cells.rpt w]
    set _n 0
    if {[catch {
        foreach _i [get_db insts -if {.name == *pre_a*}] {
            set _ref ""
            catch { set _ref [get_db $_i .base_cell.name] }
            if {$_ref eq ""} { catch { set _ref [get_db $_i .module.name] } }
            puts $_fh "[get_db $_i .name]\t$_ref"
            incr _n
            if {$_n > 4000} break
        }
    } _e]} {
        puts $_fh "query failed: $_e"
    }
    close $_fh
    puts "=== PRESERVE_HIER probe: wrote area_hier.rpt and preadder_cells.rpt"
    puts "=== ($_n instances matching *pre_a*) ==="
}
report_timing -max_paths 10  > ${REPORT_DIR}/timing.rpt
# Stamp the activity source INTO the power report. A statistical number and a
# VCD-driven number for the same design differ by a lot, and a bare power.rpt
# gives no way to tell which one it is -- that ambiguity is exactly how a
# default-activity figure ends up quoted as if it were simulation-driven.
exec echo "# switching activity source: $POWER_SRC" > ${REPORT_DIR}/power.rpt
report_power                >> ${REPORT_DIR}/power.rpt
report_qor                   > ${REPORT_DIR}/qor.rpt
check_design                 > ${REPORT_DIR}/check_design_post_synth.rpt

# ---------------------------------------------------------------------------
# 6. Outputs (for downstream Innovus P&R and Conformal LEC)
# ---------------------------------------------------------------------------
write_hdl > ${OUT_DIR}/${DESIGN}_${DESIGN_TAG}_netlist.v
write_sdc > ${OUT_DIR}/${DESIGN}_${DESIGN_TAG}.sdc
write_design -innovus -basename ${OUT_DIR}/${DESIGN}_${DESIGN_TAG}

puts "=== SYNTHESIS COMPLETE: $DESIGN ($RUN_TAG) ==="
puts "=== reports: $REPORT_DIR   outputs: $OUT_DIR ==="

exit
