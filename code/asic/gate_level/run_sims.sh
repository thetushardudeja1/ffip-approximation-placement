#!/bin/bash
# Array-level verification + VCD on the server; everything stays in this folder.
cd "$(dirname "$0")"; RTL=$(cd ../../rtl && pwd); H=$(pwd)
one(){ n=$1; shift; x=$1; shift; mkdir -p sim_$n; cd sim_$n
 [ -f cds.lib ] || echo "DEFINE worklib ./worklib" > cds.lib; mkdir -p worklib; touch hdl.var
 xrun -sv -64bit -timescale 1ns/1ps -access +r -cdslib ./cds.lib -hdlvar ./hdl.var -top array_tb "$@" +stim=$H/stim +exp=$H/stim/exp_$x.hex +vcd=$n.vcd \
  $RTL/marlin/{HA,FA,mul_9x9_signed_bw}.sv $RTL/{mult_unit,approx_adder,pe,preadder,correction_unit,correction_term_unit,baseline_pe,baseline_array_ff,systolic_array_ff}.sv $H/array_tb.sv > xrun.log 2>&1
 grep -E "RESULT|STREAM|MISMATCH|\*E" xrun.log | sed "s/^/$n: /" | head -8; cd ..; }
D(){ echo "-defparam array_tb.$1"; }
j=0
while read n x ps; do a=""; for p in $ps; do a="$a $(D $p)"; done; one $n $x $a & j=$((j+1)); [ $((j%4)) = 0 ] && wait; done <<L
A exact BASE=1
FIP exact MODE=0
FFIP exact MODE=1
B8 B8 BASE=1 KIND=1 LEVEL=8
B26 B26 BASE=1 KIND=1 LEVEL=26
B32 B32 BASE=1 KIND=1 LEVEL=32
B47 B47 BASE=1 KIND=1 LEVEL=47
C8 C8 MODE=0 KIND=1 LEVEL=8
C26 C26 MODE=0 KIND=1 LEVEL=26
C32 C32 MODE=0 KIND=1 LEVEL=32
C47 C47 MODE=0 KIND=1 LEVEL=47
E8 E8 MODE=0 E=8
E10 E10 MODE=0 E=10
L
wait; ls -l sim_*/*.vcd; echo SIMS_DONE
