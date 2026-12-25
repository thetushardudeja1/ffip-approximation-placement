#!/bin/bash
# gate_power.sh <name> <A|F> <expected> <netlist.v> <sdc>  : gate-level check + SAIF + Genus power
cd "$(dirname "$0")"; H=$(pwd); n=$1; k=$2; x=$3; N=$(readlink -f $4); C=$(readlink -f $5)
L=$PDK_CELLS
[ $k = A ] && { d="+define+GBASE -defparam gate_tb.BASE=1"; s=14.1; t=baseline_array_ff; } || { d=""; s=334.1; t=systolic_array_ff; }
T=$(tr '\n' ' ' < $N | grep -oE "module +(systolic|baseline)_array_ff[A-Za-z0-9_]*" | tail -1 | awk '{print $2}'); d="$d +define+DUTMOD=$T"; echo "$n top=$T"
mkdir -p gate_$n; cd gate_$n; [ -f cds.lib ] || echo "DEFINE worklib ./worklib" > cds.lib; mkdir -p worklib; touch hdl.var
cat > sdf.tcl <<T
read_libs $L/libs/$LIB_TT
set K $PDK_TECH/LEF
read_physical -lefs [list \$K/technology.lef \$K/sites.lef $L/LEF/$LIB_NAME.lef]
read_netlist $N
init_design
read_sdc $C
report_power > power_stat.rpt
report_area > area.rpt
report_timing > timing.rpt
write_sdf -timescale ns > d.sdf
puts SDF_OK
exit
T
genus -batch -abort_on_error -no_gui -overwrite -files sdf.tcl -log sdf < /dev/null > sdf.out 2>&1
grep -E "^SDF_OK|^Error" sdf.out
for m in zero sdf; do
 [ $m = zero ] && [ -s power_zero.rpt ] && continue
 [ $m = zero ] && { SP=-nospecify; PA=; } || { SP="-sdf_verbose"; PA=+sdf; }
cat > run.tcl <<T
run ${s}ns
dumpsaif -scope gate_tb.dut -output $m.saif -overwrite -internal
run 1600ns
dumpsaif -end
run
exit
T
xrun -64bit -sv -timescale 1ns/1ps -access +r $SP -notimingchecks -cdslib ./cds.lib -hdlvar ./hdl.var -top gate_tb $d \
  +stim=$H/stim +exp=$H/stim/exp_$x.hex -input run.tcl -v $L/behaviour/verilog/$LIB_NAME.v $N $H/gate_tb.sv $PA > $m.log 2>&1
echo "$n $m $(grep -m1 -o 'RESULT [A-Z]* checked=.*mismatches=[0-9]*' $m.log)"; grep -E '\*[EF],' $m.log | head -5
if [ $m = sdf ]; then AP=$(grep 'No. of Pathdelays' $m.log | tail -1 | grep -oE 'Annotated = [0-9.]+' | grep -oE '[0-9.]+'); echo "$n annotated_pct ${AP:-0}"
 awk -v a=${AP:-0} 'BEGIN{exit !(a>=99)}' || { echo "$n REJECTED incomplete delay annotation"; rm -f power_sdf.rpt; break; }; fi
cat > pwr_$m.tcl <<T
read_libs $L/libs/$LIB_TT
set K $PDK_TECH/LEF
read_physical -lefs [list \$K/technology.lef \$K/sites.lef $L/LEF/$LIB_NAME.lef]
read_netlist $N
init_design
read_sdc $C
read_saif -instance gate_tb/dut $m.saif
report_power > power_$m.rpt
puts PWR_OK
exit
T
genus -batch -abort_on_error -no_gui -overwrite -files pwr_$m.tcl -log pwr_$m < /dev/null > pwr_$m.out 2>&1
grep -E "^PWR_OK|^Error" pwr_$m.out; grep -A12 "Annotation Report" pwr_$m.out | grep -E "Net|Total|Pin|Port" | head -5
done
tail -3 sdf.log 2>/dev/null; grep -iE "annotat" sdf.log xrun.log | tail -4
for r in stat zero sdf; do echo "$n $r $(grep -m1 Subtotal power_$r.rpt)"; done; echo "$n GP_DONE"
