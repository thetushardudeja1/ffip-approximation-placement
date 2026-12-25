# Logged results

Every number in the paper comes from these files. [docs/FULL_RESULTS.md](../docs/FULL_RESULTS.md) shows them as tables.

| File | Content | Used in |
|---|---|---|
| `model/loa_model.csv` | Predicted and simulated error of the LOA at site D | Fig. 5(c) |
| `model/ffip_drift.csv` | Error of one FFIP register over 400 columns | explanation of Fig. 6 |
| `rtl/sweep.csv` | RTL error for each site, `L` and `R` | Fig. 6 |
| `network/summary.csv` | Accuracy of all network runs | Figs. 7, 8, 10 |
| `network/paired_stats.csv` | Change against the exact network, 95 % interval, McNemar test | Table III |
| `network/*.npz` | Prediction for every test image | source of the two files above |
| `synth/matrix_ff_16x16.csv` | Area and timing of the main designs | Figs. 9, 10 |
| `synth/fixes_16x16.csv` | FIP with MARLIN, and FFIP with shorter registers (not in the paper) | Fig. 10 |
| `synth/point_b_ff_16x16.csv` | Classical array with MARLIN | Fig. 10 |
| `synth/gate_level_power.csv` | Power from three activity sources | Figs. 9(b), 10 |
| `synth/buckets.csv` | Area by type of cell, number of flip-flops | Fig. 9(a) |
| `synth/fmax_16x16.csv` | Area at different clock periods; `r26_E10` is FIP with E, `L=10`, at 4 ns | Fig. 9(c) |
| `synth/freerunning_4.0ns.csv` | Three array sizes | Fig. 9(d) |
| `synth/layout.csv` | Cell area, wire length and power after place and route | Table IV |
| `synth/alpha_shared_3.0ns.csv` | One alpha unit per row against one shared unit | text |

**Column names**

- `rtl/sweep.csv`: `mode` 0 = FIP, 1 = FFIP. `D`, `E`, `XI` = approximate bits. `reseed` 0 = never.
- `network`: `site` MC = MARLIN in the classical array, MF = MARLIN in FIP. `adder` loa, trunc = low bits set to zero, passb = low bits of one input copied. `layer` starts at 0 and is empty when all layers are approximate.
- `synth`: `A` or `A_classic` = classical array, `B…` = classical with MARLIN, `C…` = FIP with MARLIN. In `fixes_16x16.csv`, `B_trunc…` is FFIP with shorter registers.

**Power columns.** Use only `gate_level_power.csv` and `layout.csv` for power. The power columns of the other files come from default or RTL activity and do not include glitches.
