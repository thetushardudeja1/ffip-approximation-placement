#!/bin/bash
cd "$(dirname "$0")"; S=../synthesis
g(){ bash gate_power.sh $1 $2 $3 $S/outputs_$4/*_netlist.v $(ls $S/outputs_$4/*.sdc | grep -v default) > gp_$1.out 2>&1; }
while read a; do while [ $(jobs -rp | wc -l) -ge 2 ]; do sleep 3; done; g $a & sleep 8; done <<L
A A exact mfA_classic_4.0ns_p0c0x0
C47 F C47 fxC_FIP_L47_4.0ns_p0c0x0
FIP F exact mfFIP_exact_4.0ns_p0c0x0
B47 A B47 pbB_L47_4.0ns_p0c0x0
FFIP F exact mfFFIP_exact_4.0ns_p0c0x0
C26 F C26 fxC_FIP_L26_4.0ns_p0c0x0
B26 A B26 pbB_L26_4.0ns_p0c0x0
C8 F C8 fxC_FIP_L8_4.0ns_p0c0x0
B8 A B8 pbB_L8_4.0ns_p0c0x0
C32 F C32 fxC_FIP_L32_4.0ns_p0c0x0
B32 A B32 pbB_L32_4.0ns_p0c0x0
FIP_D2 F D2 mfFIP_D_L2_4.0ns_p2c0x0
FIP_E8 F E8 mfFIP_E_L8_4.0ns_p0c8x0
FIP_XI8 F XI8 mfFIP_XI_L8_4.0ns_p0c0x8
FFIP_D2 F FD2 mfFFIP_D_L2_4.0ns_p2c0x0
FFIP_E8 F E8 mfFFIP_E_L8_4.0ns_p0c8x0
FFIP_XI8 F XI8 mfFFIP_XI_L8_4.0ns_p0c0x8
L
wait; echo ALL_DONE
