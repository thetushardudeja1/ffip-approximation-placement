#!/bin/bash
# pnr.sh <name> <netlist> <sdc> : place, CTS, route, extract. Same recipe for every design.
cd "$(dirname "$0")"; n=$1; N=$(readlink -f $2); C=$(readlink -f $3); mkdir -p pnr_$n; cd pnr_$n
L=$PDK_CELLS; TK=$PDK_TECH
Q=$(ls $TK/QRC_TECHFILE/*ominal*/qrcTechFile $TK/QRC_TECHFILE/*ominal* 2>/dev/null | head -1); echo "QRC $Q"
T=$(tr '\n' ' ' < $N | grep -oE "module +(systolic|baseline)_array_ff[A-Za-z0-9_]*" | tail -1 | awk '{print $2}')
# propagated clock after CTS; everything else as synthesized
grep -v set_ideal_network $C > d.sdc
cat > mmmc.tcl <<X
create_library_set -name ls -timing {$L/libs/$LIB_TT}
create_timing_condition -name tc -library_sets ls
create_rc_corner -name rc -qrc_tech $Q -temperature 25
create_delay_corner -name dc -timing_condition tc -rc_corner rc
create_constraint_mode -name cm -sdc_files {d.sdc}
create_analysis_view -name av -constraint_mode cm -delay_corner dc
set_analysis_view -setup av -hold av
X
cat > pnr.tcl <<X
set_multi_cpu_usage -local_cpu 4
set_db init_power_nets vdd
set_db init_ground_nets gnd
read_mmmc mmmc.tcl
read_physical -lef {$TK/LEF/technology.lef $TK/LEF/sites.lef $L/LEF/$LIB_NAME.lef}
read_netlist $N -top $T
init_design
set_db design_process_node 28
connect_global_net vdd -type pg_pin -pin_base_name vdd -inst_base_name *
connect_global_net gnd -type pg_pin -pin_base_name gnd -inst_base_name *
create_floorplan -core_density_size 1.0 0.70 5 5 5 5
puts "PNR_FP [get_db current_design .bbox] sites [get_db [get_db rows] .site.name -unique]"
set_db timing_analysis_type ocv
set_db timing_analysis_cppr both
set_db design_top_routing_layer M6
set_db place_global_place_io_pins true
place_opt_design
puts PNR_PLACED
set_db cts_target_skew 0.08
clock_opt_design
puts PNR_CTS
route_design
puts PNR_ROUTED
set_db extract_rc_engine post_route
set_db extract_rc_effort_level medium
set_db delaycal_enable_si true
opt_design -post_route -setup -hold
extract_rc
write_db final.db
write_netlist final.v
write_parasitics -spef_file d.spef -rc_corner rc
write_sdf -view av d.sdf
puts PNR_SAVED
report_timing -max_paths 5 > timing.rpt
report_timing -early -max_paths 3 > hold.rpt
report_area > area.rpt
report_power > power_stat.rpt
report_summary -no_html -out_file summary.rpt
check_drc -out_file drc.rpt
check_connectivity -type regular -out_file conn.rpt
puts PNR_OK
exit
X
innovus -stylus -no_gui -batch -files pnr.tcl -log pnr -overwrite < /dev/null > pnr.out 2>&1
grep -E "^PNR_|\*\*ERROR" pnr.out | head -20; echo "$n PNR_END"
