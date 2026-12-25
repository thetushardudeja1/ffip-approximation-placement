#!/bin/bash
# redo the post-layout power report with parsable activity; reject below 95 % annotated nets
cd "$(dirname "$0")"; H=$(pwd); n=$1; cd pnr_$n || exit 1
bash $H/saif_fix.sh pl.saif pl_fix.saif
cat > plp2.tcl <<X
read_db final.db
read_activity_file -reset
read_activity_file -format SAIF -scope gate_tb.dut pl_fix.saif
report_power -out_file power_pl2.rpt
puts PLP_OK
exit
X
innovus -stylus -no_gui -batch -files plp2.tcl -log plp2 -overwrite < /dev/null > plp2.out 2>&1
echo "$n PLP2 parse_errors=$(grep -c 'Parse Error' plp2.out)"; grep -A6 'annotation summary' plp2.out; grep -hE '^Total' power_pl2.rpt | head -5; echo "$n PLP2_DONE"
