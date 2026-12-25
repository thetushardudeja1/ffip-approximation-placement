# Where the errors are injected

In every test only one group of adders is approximate. Everything else is exact.

![Analysis](../figures/architecture/fig02_tpe_analysis.png)

| Site | Adders | Number at 16×16 | Effect of an error | RTL parameter |
|---|---|---|---|---|
| **D** | The two sums before the multiplier, 9 bits | 256 | Multiplied by the other sum | `PREADD_APPROX_BITS` |
| **E** | Subtraction of alpha and beta at the end of a row, 28 bits | 32 | Added to the output | `CORR_APPROX_BITS` |
| **XI** | Accumulation inside the shared alpha unit, 23 bits | 8 additions per alpha value | Added, and the same for every output of the row | `XI_APPROX_BITS` |

The approximate adder is the **lower-part OR adder (LOA)**. It replaces the lowest `L` bits of the addition by OR gates and takes one carry from the top pair of these bits. `L = 0` is exact.

## Example

`a0=6, a1=15, b0=5, b1=3`. The exact result is 75.

- At **D** with `L=2`, `6+3` becomes 11 instead of 9. The result is `11·20 − 90 − 15 = 115`. The error of 2 has become 40.
- The same error of 2 at **E** gives 77. The error stays 2.

## Four levels

| Level | Injected error | Files |
|---|---|---|
| Error model | Random errors, then the real LOA | `code/golden_model/c1_analytical.py`, `c1_recurrence.py`, `karatsuba.py`, `results/model/loa_model.py` |
| RTL | LOA in the SystemVerilog adders | `code/rtl/cocotb_sim/run_systolic_array_ff.py`, `results/rtl/sweep.py` |
| Neural networks | LOA at one site in every layer | `code/golden_model/nn_eval_full.py` |
| Circuit | LOA in the synthesized netlist | `code/asic` |

In FFIP the sum stays in a register, so an error at D also accumulates over the columns. Loading a fresh sum every `R` columns (`--reseed R`) limits this.
