# Approximation Placement in FIP and FFIP Matrix-Multiply Arrays

**Authors:** Tushar Dudeja, Ragunath G, Vellore Institute of Technology (VIT)

SystemVerilog arrays, error models, neural-network tests and 28-nm results for one question:
**if a matrix-multiply array uses the Fast Inner Product (FIP), where can its adders be approximate, and how much does that save?**

> **Status.** A manuscript on this work is in preparation. The authors are still verifying the results, so numbers may change. Please contact the authors before reusing the material.

## Main results

Arrays of 16×16, 28-nm FD-SOI, 250 MHz, equal throughput, 8-bit signed inputs.

| Exact array | Area (µm²) | Power (mW) | Multipliers |
|---|---|---|---|
| Classical | 72,991 | 29.62 | 256 |
| **FIP** | **62,624 (−14.2 %)** | **20.85 (−29.6 %)** | **144** |
| FFIP | 77,795 (+6.6 %) | 22.67 (−23.5 %) | 144 |

Power comes from gate-level simulation with annotated delays. After place and route the FIP power saving is 33.8 %.

| Approximate adders placed at | ResNet-8 / ResNet-20 accuracy loss (points) | Extra power saving over exact FIP |
|---|---|---|
| **D**, before the multiplier, 2 bits | 2.74 / 1.55 | 6.7 % |
| **E**, after the multiplier, 8 bits | 0.00 / 0.05 | 1.2 % |
| **XI**, inside the alpha unit, 8 bits | 3.62 / 1.36 | 0.3 % |

1. Most of the saving comes from FIP itself.
2. The adders before the multiplier should stay exact. One approximate bit already costs 2.35 / 1.42 points.
3. The adders after the multiplier tolerate 8 approximate bits, but they are a small part of the circuit.
4. FIP is the smaller choice up to about 500 MHz. At 625 MHz its area grows to 20.5 % above the classical array, and FFIP is better.

## How it works

FIP replaces two products by one product and two corrections:

```
a0·b0 + a1·b1 = (a0 + b1)·(a1 + b0) − a0·a1 − b0·b1
                 └─ site D ─┘         alpha   beta
```

FFIP keeps the two sums in registers and updates them from column to column. An error at D is multiplied by the other sum. An error at E or XI is only added.

![Processing elements](figures/architecture/fig03_processing_elements.png)

| Topic | Read |
|---|---|
| The arrays, the shared correction units and the RTL modules | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Where errors are injected, and at which level | [docs/ERROR_INJECTION.md](docs/ERROR_INJECTION.md) |
| Every figure: what was tested, how to read it, what it shows | [docs/RESULTS.md](docs/RESULTS.md) |
| How each test was done and checked | [docs/METHODS.md](docs/METHODS.md) |
| Every logged number as a table | [docs/FULL_RESULTS.md](docs/FULL_RESULTS.md) |
| Parameters, ports and timing of the arrays | [docs/RTL_REFERENCE.md](docs/RTL_REFERENCE.md) |
| Commands to repeat the tests | [docs/REPRODUCE.md](docs/REPRODUCE.md) |
| Terms, questions and answers | [docs/FAQ.md](docs/FAQ.md) |
| What changed between versions | [CHANGELOG.md](CHANGELOG.md) |

## Repository layout

```
code/
  rtl/                 SystemVerilog arrays and adders
    cocotb_sim/        simulation tests (Icarus Verilog + cocotb)
  golden_model/        Python reference, error models, network evaluation
  asic/
    synthesis/         Cadence Genus scripts
    gate_level/        netlist simulation, power, place and route
figures/
  architecture/        block diagrams
  results/             result figures
  data/                data of the error-model figure
  plot_results.py      draws all result figures from results/
results/
  model/  rtl/  network/  synth/      logged data behind every figure
docs/                  documentation, make_tables.py
```

Each main folder has its own README.

## Suggested reading order

1. This page, then [ERROR_INJECTION](docs/ERROR_INJECTION.md) for the idea with a small example.
2. [RESULTS](docs/RESULTS.md) for the figures.
3. [ARCHITECTURE](docs/ARCHITECTURE.md) and [RTL_REFERENCE](docs/RTL_REFERENCE.md) to use the hardware.
4. [METHODS](docs/METHODS.md) and [REPRODUCE](docs/REPRODUCE.md) to check or repeat the work.

## Quick start

```bash
pip install -r requirements.txt            # Icarus Verilog must also be on PATH
python code/golden_model/ffip.py           # FIP and FFIP equal the classical product
python code/rtl/cocotb_sim/run_systolic_array_ff.py --m 16 --k 16
python figures/plot_results.py             # redraw the figures from the logged data
python docs/make_tables.py                 # rewrite docs/FULL_RESULTS.md
```

## What is not included

- **Foundry files.** The 28-nm kit is confidential. The ASIC scripts read its location from environment variables, and tool reports are reduced to summary tables.
- **MARLIN** (approximate multipliers and trained networks) and **CIFAR-10**. See [docs/REPRODUCE.md](docs/REPRODUCE.md) for where to get them.

## References

- S. Winograd, "A new algorithm for inner product," *IEEE Trans. Computers*, 1968.
- T. E. Pogue and N. Nicolici, "Fast inner-product algorithms and architectures for deep neural network accelerators," *IEEE Trans. Computers*, 2024. [Code](https://github.com/trevorpogue/algebraic-nnhw)
- F. Guella et al., "MARLIN," *IEEE Trans. Circuits Syst. I*, 2024. [Code](https://github.com/vlsi-lab/MARLIN)
- H. R. Mahdiani et al., "Bio-inspired imprecise computational blocks for efficient VLSI implementation of soft-computing applications," *IEEE Trans. Circuits Syst. I*, 2010 (lower-part OR adder).
