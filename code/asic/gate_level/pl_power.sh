#!/bin/bash
# pl_power.sh <name> <A|F> <expected>: post-layout netlist check (SDF from extracted RC) + activity power in Innovus
cd "$(dirname "$0")"; H=$(pwd); n=$1; k=$2; x=$3; cd pnr_$n || exit 1
grep -q ^PNR_OK pnr.out || { echo "$n no finished layout"; exit 1; }
L=$PDK_CELLS
T=$(tr '\n' ' ' < final.v | grep -oE "module +(systolic|baseline)_array_ff[A-Za-z0-9_]*" | tail -1 | awk '{print $2}')
[ $k = A ] && { d="+define+GBASE -defparam gate_tb.BASE=1"; s=14.9; } || { d=""; s=334.9; }
[ -f cds.lib ] || echo "DEFINE worklib ./worklib" > cds.lib; mkdir -p worklib; touch hdl.var
# inputs change 0.8 ns after the edge, as constrained (clock now has insertion delay)
sed 's/#0\.1; endtask/#0.8; endtask/' $H/gate_tb.sv > tb_pl.sv; grep -c '#0.8; endtask' tb_pl.sv
printf 'run %sns\ndumpsaif -scope gate_tb.dut -output pl.saif -overwrite -internal\nrun 1600ns\ndumpsaif -end\nrun\nexit\n' $s > run.tcl
xrun -64bit -sv -timescale 1ns/1ps -access +r -sdf_verbose -notimingchecks -cdslib ./cds.lib -hdlvar ./hdl.var -top gate_tb $d +define+DUTMOD=$T \
  +stim=$H/stim +exp=$H/stim/exp_$x.hex -input run.tcl -v $L/behaviour/verilog/$LIB_NAME.v final.v tb_pl.sv +sdf > pl_sim.log 2>&1
echo "$n pl $(grep -m1 -o 'RESULT [A-Z]* checked=.*mismatches=[0-9]*' pl_sim.log)"; grep -E '\*[EF],' pl_sim.log | head -5
AP=$(grep 'No. of Pathdelays' pl_sim.log | tail -1 | grep -oE 'Annotated = [0-9.]+' | grep -oE '[0-9.]+'); echo "$n pl annotated_pct ${AP:-0}"
awk -v a=${AP:-0} 'BEGIN{exit !(a>=99)}' || { echo "$n REJECTED"; exit 1; }
cat > plp.tcl <<X
read_db final.db
read_activity_file -reset
read_activity_file -format SAIF -scope gate_tb/dut pl.saif
report_power -out_file power_pl.rpt
puts PLP_OK
exit
X
innovus -stylus -no_gui -batch -files plp.tcl -log plp -overwrite < /dev/null > plp.out 2>&1
grep -E "^PLP_OK|\*\*ERROR" plp.out | head; grep -iE "annotat|coverage" plp.out | head -5; grep -E "Total (Internal|Switching|Leakage)? *Power" power_pl.rpt | head; echo "$n PL_DONE"
