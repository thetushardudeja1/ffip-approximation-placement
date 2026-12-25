# Reproducing the results

## Software

Python 3.10 or newer, `pip install -r requirements.txt`, and [Icarus Verilog](https://steveicarus.github.io/iverilog/) 12. The network tests also need PyTorch and torchvision; a GPU is recommended.

## 1. Error models

```bash
python code/golden_model/ffip.py               # exactness of FIP and FFIP
python code/golden_model/error_injection.py    # random errors at each site
python code/golden_model/c1_recurrence.py      # error kept in the FFIP register
python code/golden_model/karatsuba.py
python results/model/loa_model.py              # model of the real LOA
python results/model/ffip_drift.py             # drift of one FFIP register
```

In the code, "C1" is the working name of the placement analysis.

## 2. RTL simulation

```bash
cd code/rtl/cocotb_sim
python run_approx_adder.py
python run_baseline_array_ff.py --m 16 --k 16
python run_systolic_array_ff.py --m 16 --k 16                        # exact FIP and FFIP
python run_systolic_array_ff.py --m 4 --k 8 --n 400 --corr 8         # site E, 8 bits
python run_systolic_array_ff.py --m 4 --k 8 --n 400 --preadd 2       # site D, 2 bits
python run_systolic_array_ff.py --modes 1 --preadd 2 --reseed 4      # FFIP with re-seeding
```

`--xi` selects site XI. The full sweep of Fig. 6 is `python results/rtl/sweep.py code/rtl/cocotb_sim <output folder>`.

## 3. Networks

1. Clone [MARLIN](https://github.com/vlsi-lab/MARLIN) into `code/MARLIN-main`. It provides the trained 8-bit networks and the multiplier tables.
2. Download CIFAR-10 with torchvision.
3. Run `python code/golden_model/nn_eval_full.py --help` for the options. `nn_eval_marlin.py` runs the MARLIN cases.

`python results/network/stats.py` recomputes the paired statistics from the stored predictions (needs SciPy).

## 4. Synthesis, power and layout

These steps need Cadence Genus, Xcelium and Innovus and a 28-nm standard-cell kit. For the MARLIN designs, copy `HA.sv`, `FA.sv` and `mul_9x9_signed_bw.sv` from MARLIN into `code/rtl/marlin`; the synthesis script reads them for every streaming array.

```bash
export PDK_CELLS=...   # standard-cell kit (libs/, LEF/, behaviour/)
export PDK_TECH=...    # technology kit (LEF/, QRC_TECHFILE/)
export LIB_NAME=...    # base name of the cell library
export LIB_TT=...      # file name of the typical-corner .lib
```

| Step | Script |
|---|---|
| Synthesis of the main designs | `code/asic/synthesis/run_matrix_ff.sh` |
| Test vectors | `code/asic/gate_level/gen_stim.py` |
| Netlist simulation and power | `code/asic/gate_level/gate_power.sh`, `gp_all.sh` |
| Place and route | `code/asic/gate_level/pnr.sh` |
| Power after layout | `code/asic/gate_level/pl_power.sh`, `plfix.sh` |

The public copies of these scripts had their kit paths replaced by the variables above and have not been rerun in this form.

## 5. Figures and tables

`python figures/plot_results.py` redraws Figs. 5 to 10 from the files in `results/`. `python docs/make_tables.py` writes the tables in [FULL_RESULTS.md](FULL_RESULTS.md).
