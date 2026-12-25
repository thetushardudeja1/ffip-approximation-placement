# Python models

| File | Purpose |
|---|---|
| `ffip.py` | Exact classical, FIP and FFIP products, with optional error inputs. Running it compares the three |
| `approx_ops.py` | Lower-part OR adder, bit for bit the same as the RTL |
| `error_injection.py` | Random errors at each place |
| `c1_analytical.py` | Formula for the error at each place, compared with simulation. The last part needs MARLIN |
| `c1_recurrence.py` | Error that stays in the FFIP register |
| `loa_bias.py` | Mean error of the LOA |
| `karatsuba.py` | The same test for Karatsuba multiplication |
| `approx_gemm_torch.py` | FIP matrix product for the GPU, with a self-test against `ffip.py` |
| `nn_eval_full.py` | Network accuracy with approximate adders. Source of Figs. 7 and 8 |
| `nn_eval_marlin.py` | Network accuracy with MARLIN multipliers |
| `nn_accuracy.py` | Earlier, smaller network test |
| `marlin_lut.py`, `marlin_error_model.py` | Read the tables of MARLIN |
| `point_b_error.py`, `fip_plus_marlin.py` | Error of MARLIN multipliers with random inputs |

The model of the real LOA is in `results/model/loa_model.py`, beside its result.

The files that use MARLIN need its repository in `code/MARLIN-main`. See [docs/REPRODUCE.md](../../docs/REPRODUCE.md).
