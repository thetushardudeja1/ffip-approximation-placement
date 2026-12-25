# Approximation Placement in FIP and FFIP Matrix-Multiply Arrays

**Authors:** Tushar Dudeja, Ragunath G, Vellore Institute of Technology (VIT)

Neural networks spend most of their computation on matrix products, and the multipliers for them take a large part of a chip. The **Fast Inner Product (FIP)** needs about half the multipliers and is exact. **Approximate adders** are cheaper but make small errors. This project combines the two and answers one question:

> **Where in a FIP array can the adders be approximate, and how much does that save?**

It contains the SystemVerilog arrays, error models, tests with ResNet-8 and ResNet-20 on 10,000 images, and results in 28-nm technology up to the layout.

> **Status.** A manuscript on this work is in preparation. The authors are still verifying the results, so numbers may change. Please contact the authors before reusing the material.

**Contents:** [Short answer](#short-answer) · [The idea](#the-idea) · [The arrays](#the-arrays) · [Results](#results) · [Conclusions](#conclusions) · [Repository](#repository) · [Quick start](#quick-start) · [Documentation](#documentation) · [Limits](#limits) · [References](#references)

---

## Short answer

1. **Exact FIP gives most of the benefit:** 14.2 % less area and 29.6 % less power than a classical array with the same throughput.
2. **The adders before the multiplier must stay exact.** One approximate bit already costs 2.35 points of accuracy in ResNet-8 and 1.42 points in ResNet-20.
3. **The adders after the multiplier can have 8 approximate bits** with no measurable loss. They are a small part of the circuit, so this saves only 1.2 % more power.
4. **The error can be calculated in advance,** within 0.2 % of the simulation for the real adder.

---

## The idea

FIP replaces two products by one product and two corrections:

```
a0·b0 + a1·b1 = (a0 + b1)·(a1 + b0) − a0·a1 − b0·b1
                 └─ site D ─┘         alpha   beta
```

Alpha depends only on the row of `A` and beta only on the column of `B`, so both can be shared. **FFIP** keeps the two sums in registers and updates them from column to column. This allows a faster clock but needs more registers.

There are three places for approximate adders:

| Site | Adders | Number at 16×16 | Effect of an error |
|---|---|---:|---|
| **D** | the two sums before the multiplier | 256 | multiplied by the other sum |
| **E** | subtraction of alpha and beta | 32 | only added to the output |
| **XI** | additions inside the shared alpha unit | 8 per alpha value | only added, but the same for a whole row |

**Example.** Take `a0=6, a1=15, b0=5, b1=3`. The exact result is `9·20 − 90 − 15 = 75`.

- An error of 2 at **D** gives `11·20 − 90 − 15 = 115`. The error has grown from 2 to **40**.
- An error of 2 at **E** gives `77`. The error is still **2**.

The approximate adder is the lower-part OR adder (LOA). It replaces the lowest `L` bits of the addition by OR gates. `L = 0` is exact.

---

## The arrays

![Processing elements](figures/architecture/fig03_processing_elements.png)

*Hardware for four products: (a) two classical processing elements, (b) one FIP element, (c) one FFIP element with four registers.*

![Streaming array](figures/architecture/fig04_streaming_array.png)

*One alpha unit and one beta unit serve all rows. All arrays accept one column in every clock cycle.*

| Multipliers at 16×16 | Main | Correction | Total |
|---|---:|---:|---:|
| Classical | 256 | 0 | 256 |
| FIP with one alpha unit per row | 128 | 136 | 264 |
| **FIP or FFIP with shared units (this work)** | 128 | 16 | **144** |

Without sharing, FIP would need more multipliers than the classical array.

---

## Results

This is a summary. **[docs/RESULTS.md](docs/RESULTS.md) explains every figure in detail,** with the test, the numbers and the reasons.

### 1. The error can be predicted

![Error model](figures/results/fig05_error_model.png)

- (a) The same random error is 19 to 26 times larger at the output when it enters at D than at E. Formula and measurement differ by at most 1.21 %.
- (b) In FFIP the error stays in the register and grows with every column. In FIP it does not.
- (c) For the real LOA the formula is within 0.2 % of the simulation.
- (d) Karatsuba multiplication shows the same order of the places.

### 2. The RTL shows the same error

![RTL error](figures/results/fig06_rtl_error.png)

| RMSE | L = 2 | L = 4 | L = 6 | L = 8 |
|---|---:|---:|---:|---:|
| E | 1.8 | 6.7 | 26.3 | 97.3 |
| XI | 1.8 | 9.3 | 29.6 | 130.1 |
| D in FIP | 145.5 | 620.1 | 2,687 | 4,414 |
| D in FFIP | 57,370 | 42,670 | 45,541 | 5,481 |

Two approximate bits at D are worse than eight at E. In FFIP the stored sum also drifts away from the correct value. Loading a fresh sum every `R` columns limits this: at `L = 2` the RMSE falls from 57,370 to 3,504 for `R = 64` and to 302 for `R = 4`.

### 3. Networks tolerate errors at E but not at D

![Network accuracy](figures/results/fig07_network_accuracy.png)

| Top-1 accuracy (%) | ResNet-8 | ResNet-20 |
|---|---:|---:|
| Exact | 85.38 | 91.60 |
| E, 8 bits | 85.38 | 91.55 |
| E, 10 bits | 84.74 | 91.25 |
| XI, 6 bits | 85.27 | 91.48 |
| XI, 8 bits | 81.76 | 90.24 |
| D, 1 bit | 83.03 | 90.18 |
| D, 8 bits | 11.29 | 10.23 |

With 8 approximate bits nothing measurable happens at E, while at D the networks only guess. Two other approximate adders gave the same picture, so the place matters more than the type of adder.

![Site D in networks](figures/results/fig08_site_D_in_networks.png)

Site D cannot be rescued. Re-seeding FFIP every four columns still leaves only 29.47 % and 59.24 % accuracy. Approximating a single layer of ResNet-20 with 8 bits costs 5.9 to 82.4 points.

### 4. Exact FIP is smaller and uses less power

![Area and power](figures/results/fig09_area_power.png)

| 16×16, 250 MHz | Classical | FIP | FFIP |
|---|---:|---:|---:|
| Area (µm²) | 72,991 | **62,624 (−14.2 %)** | 77,795 (+6.6 %) |
| Power (mW) | 29.62 | **20.85 (−29.6 %)** | 22.67 (−23.5 %) |
| Power after place and route (mW) | 31.15 | **20.62 (−33.8 %)** | 20.79 (−33.3 %) |
| Flip-flops | 3,428 | 2,839 | 5,286 |

- **Why not half the area?** FIP multiplies 9-bit numbers, not 8-bit ones, and needs additional adders. The arithmetic area falls by only 6.6 %. The rest of the saving is in registers, other cells and wiring.
- **Why is the power saving larger?** Signals arrive at a multiplier at different times, and its gates switch several times per cycle (glitching). The classical array has twice as many products in a longer chain and suffers most. Only a simulation with delays shows this: the default estimate of the tool gives almost the same power for all three arrays.
- **Why is FFIP larger?** It stores every sum and needs 2447 more flip-flops than FIP. On an FPGA these registers are available beside the multipliers. In a chip each one costs area.
- **Clock:** FIP is the smallest array up to 500 MHz. At 625 MHz it is 20.5 % larger than the classical array, and FFIP is the better of the two.
- **Size:** FIP is 14.3 % larger at 3×8, 9.5 % smaller at 8×16 and 14.2 % smaller at 16×16.

### 5. Choosing a design

![Power against accuracy](figures/results/fig10_power_vs_accuracy.png)

Each point is one 16×16 design. Lower left is better. In the gray band the loss is at most one point.

| Approximate FIP against exact FIP | Power | Loss, ResNet-8 / ResNet-20 (points) | Usable? |
|---|---:|---:|---|
| E, 8 bits | −1.2 % | 0.00 / 0.05 | yes |
| **E, 10 bits** | **−1.6 %** | **0.64 / 0.35** | **yes** |
| XI, 8 bits | −0.3 % | 3.62 / 1.36 | no |
| D, 2 bits | −6.7 % | 2.74 / 1.55 | no |

The large saving is at D, where the error is not acceptable. The safe place E has few adders. With the published approximate multiplier MARLIN in both arrays, FIP needs 25 to 29 % less area and 8 to 11 % less power than the classical array. At strong MARLIN levels, however, FIP loses much more accuracy, so such a multiplier must be tested with real network data.

---

## Conclusions

| Situation | Recommendation |
|---|---|
| About eight rows or more, up to 500 MHz | Exact FIP with shared alpha and beta |
| Higher clock rate | FFIP |
| Adders before the multiplier | Keep them exact |
| Adders after the multiplier | Up to 8 approximate bits, for about 1 % more saving |
| Estimating power | Simulate the netlist with real delays |

---

## Repository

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
docs/                  documentation, report (PDF), make_tables.py
```

Each main folder has its own README.

## Quick start

```bash
pip install -r requirements.txt            # Icarus Verilog must also be on PATH
python code/golden_model/ffip.py           # FIP and FFIP equal the classical product
python code/rtl/cocotb_sim/run_systolic_array_ff.py --m 16 --k 16
python figures/plot_results.py             # redraw the figures from the logged data
python docs/make_tables.py                 # rewrite docs/FULL_RESULTS.md
```

## Documentation

| Page | Content |
|---|---|
| [**Project report (PDF)**](docs/Project_report.pdf) | 19 pages with index: where errors are injected, how the graphs are related, why each is needed, and all results in detail |
| [**Results explained**](docs/RESULTS.md) | Every figure: test, numbers, reasons, meaning |
| [Error injection](docs/ERROR_INJECTION.md) | Where errors are added, and at which level |
| [Architecture](docs/ARCHITECTURE.md) | The arrays and the shared units |
| [RTL reference](docs/RTL_REFERENCE.md) | Parameters, ports, timing |
| [Methods](docs/METHODS.md) | How each test was done and checked |
| [Full results](docs/FULL_RESULTS.md) | The logged numbers as tables |
| [Reproduce](docs/REPRODUCE.md) | Commands to repeat the tests |
| [FAQ](docs/FAQ.md) | Terms, questions and answers |
| [Changes](CHANGELOG.md) | What changed between versions |

## Limits

- Two small networks and one dataset, without retraining.
- Power with random inputs, at one corner (0.85 V, 25 °C).
- Layouts without a power grid; memories are not included.
- MARLIN multiplies 9-bit numbers although the classical array needs only 8.

**Not included:** the 28-nm kit is confidential. The ASIC scripts read its location from environment variables, and tool reports are reduced to summary tables. MARLIN and CIFAR-10 must be downloaded from their own sources; see [docs/REPRODUCE.md](docs/REPRODUCE.md).

## References

- S. Winograd, "A new algorithm for inner product," *IEEE Trans. Computers*, 1968.
- T. E. Pogue and N. Nicolici, "Fast inner-product algorithms and architectures for deep neural network accelerators," *IEEE Trans. Computers*, 2024. [Code](https://github.com/trevorpogue/algebraic-nnhw)
- F. Guella et al., "MARLIN," *IEEE Trans. Circuits Syst. I*, 2024. [Code](https://github.com/vlsi-lab/MARLIN)
- H. R. Mahdiani et al., "Bio-inspired imprecise computational blocks for efficient VLSI implementation of soft-computing applications," *IEEE Trans. Circuits Syst. I*, 2010 (lower-part OR adder).
