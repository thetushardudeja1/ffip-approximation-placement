# ASIC scripts

| Step | Script | Output |
|---|---|---|
| 1. Synthesis of one design | `synthesis/run_genus.sh`, `synth_systolic_array.tcl` | Netlist, constraints, reports |
| 2. Main designs | `synthesis/run_matrix_ff.sh` | `matrix_ff_16x16.csv` |
| Array sizes | `synthesis/run_freerunning.sh` | `freerunning_4.0ns.csv` |
| MARLIN in the classical array | `synthesis/run_point_b_ff.sh` | `point_b_ff_16x16.csv` |
| MARLIN in FIP | `synthesis/run_fixes.sh` | `fixes_16x16.csv` |
| Shared alpha unit | `synthesis/run_alpha_shared.sh` | `alpha_shared_3.0ns.csv` |
| Many designs at once | `synthesis/run_parallel.sh` | one CSV for all points |
| 3. Input data and expected outputs | `gate_level/gen_stim.py` | `stim/` |
| 4. RTL check | `gate_level/run_sims.sh`, `array_tb.sv` | pass or fail |
| 5. Netlist check and power | `gate_level/gate_power.sh`, `gp_all.sh`, `gate_tb.sv` | `gate_level_power.csv` |
| 6. Place and route | `gate_level/pnr.sh` | `layout.csv` |
| 7. Power after layout | `gate_level/pl_power.sh`, `plfix.sh`, `saif_fix.sh` | `layout.csv` |

The kit is confidential and not included. Set `PDK_CELLS`, `PDK_TECH`, `LIB_NAME` and `LIB_TT` first; see [docs/REPRODUCE.md](../../docs/REPRODUCE.md#4-synthesis-power-and-layout). The scripts here have not been rerun after their paths were replaced by these variables.
