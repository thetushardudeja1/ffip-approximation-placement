# Architecture

All arrays are output-parallel: `M` rows, inner products of length `K`, one output column per clock cycle after the pipeline has filled. Inputs are signed 8-bit, the product chain is 23 bits and the outputs are 28 bits.

## From classical to FIP to FFIP

| Classical | FIP | FFIP |
|---|---|---|
| ![](../figures/architecture/fig01a_datapath_classical.png) | ![](../figures/architecture/fig01b_datapath_fip.png) | ![](../figures/architecture/fig01c_datapath_ffip.png) |

- **Classical:** one multiplier per product.
- **FIP:** two 9-bit sums, one multiplier for two products, two corrections (alpha and beta).
- **FFIP:** the sums are kept in registers and updated by the difference between columns. This shortens the critical path and adds registers.

## Streaming array

![Streaming array](../figures/architecture/fig04_streaming_array.png)

- **Alpha** depends only on the stationary row, so one shared unit computes it for all rows before streaming starts.
- **Beta** depends only on the column, so one unit serves all rows during streaming.

| 16×16 array | Main multipliers | Correction multipliers | Total |
|---|---|---|---|
| Classical | 256 | 0 | 256 |
| FIP, one alpha unit per row | 128 | 136 | 264 |
| FIP or FFIP, shared alpha unit | 128 | 16 | 144 |

## RTL modules (`code/rtl`)

| File | Purpose |
|---|---|
| `systolic_array_ff.sv` | FIP (`MODE=0`) and FFIP (`MODE=1`) streaming array used for all main results |
| `baseline_array_ff.sv` | Classical streaming array of equal throughput |
| `pe.sv`, `baseline_pe.sv` | Processing elements |
| `preadder.sv` | The sums before the multiplier (site D) |
| `correction_unit.sv` | Subtraction of alpha and beta (site E) |
| `correction_term_unit.sv` | Computes alpha (site XI) and beta |
| `approx_adder.sv` | Lower-part OR adder with a selectable number of approximate bits |
| `mult_unit.sv` | Selects an exact or a MARLIN multiplier |
| `systolic_array.sv`, `baseline_array.sv`, `mac_lane.sv`, `accumulator.sv` | Earlier version that does not accept a column every cycle; used only for the 3×8 test of the shared alpha unit |

Files ending in `_ff` are *free-running* arrays. The suffix does not mean FFIP.

Parameters, ports and timing are in [RTL_REFERENCE.md](RTL_REFERENCE.md).
