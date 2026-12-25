# Methods

This page describes how each result was produced. The commands are in [REPRODUCE.md](REPRODUCE.md).

## Overview

```mermaid
flowchart LR
  A[Python reference<br/>ffip.py] --> B[Error model<br/>Fig. 5]
  A --> C[RTL simulation<br/>Fig. 6]
  A --> D[ResNet-8 and ResNet-20<br/>Figs. 7, 8]
  C --> E[Synthesis in Genus<br/>Fig. 9]
  E --> F[Netlist simulation<br/>with delays]
  F --> G[Power<br/>Figs. 9, 10]
  E --> H[Place and route<br/>in Innovus]
  H --> F
  D --> I[Accuracy against power<br/>Fig. 10]
  G --> I
```

Each level is checked against the one before it. The Python reference is compared with the ordinary matrix product, the RTL with the Python reference, and the netlists with the same expected outputs as the RTL.

## 1. Reference model

`ffip.py` calculates the product in three ways: classical, FIP and FFIP. The self-test compares them on random integer matrices, and all results must be equal. `approx_ops.py` contains the approximate adder, bit for bit the same as `approx_adder.sv`.

## 2. Error model

Two kinds of error are studied.

- **Random errors.** An integer from a small symmetric range is added at one place with a given probability. Five combinations of `K`, size and probability are used, with five seeds of 400 trials each.
- **The real LOA.** Its error is not random. It depends on the operands and has a mean of +1/4 for random operands. The model uses the exact first and second moments of the adder for the operand distribution.

At site D an error is multiplied by the opposite sum:

```
(p + e)·q − p·q = e·q
```

At E and XI the error goes directly into the output. In FFIP the sum stays in a register. If each update adds an independent error, its variance grows in proportion to the number of updates since the last fresh sum. With the real LOA the stored value also drifts by about +0.5 per column for `L = 2, 4, 6`; see [RESULTS.md](RESULTS.md#42-why-ffip-fails-without-re-seeding).

## 3. RTL simulation

- Icarus Verilog with cocotb. The testbench calls the Python reference directly.
- Exact designs: every output must be equal, and one column must leave the array in every cycle. The test fails if the pipeline stalls.
- Approximate designs: the difference from the exact output is recorded (RMSE, mean, largest error).
- `M=4, K=8, N=400`, six seeds, inputs from −64 to 63. This gives 9600 outputs per setting.

## 4. Neural networks

- Trained 8-bit ResNet-8 and ResNet-20 from the MARLIN repository, CIFAR-10 test set (10,000 images), no retraining.
- Every convolution and fully connected layer is calculated as an integer matrix product with FIP. The weights are the stationary matrix `A`, and the activations are the streamed matrix `B`.
- One site is approximate in all layers. The other sites are exact.
- The activation range is taken from each batch of 25 images, in the order of the dataset.
- The prediction for every image is stored. Two settings can therefore be compared image by image: `stats.py` gives a 95 % confidence interval of the difference and the McNemar test.
- The site-D runs of FFIP use the same update and register width (9 bits) as the RTL.

## 5. Synthesis

| Item | Setting |
|---|---|
| Tool | Cadence Genus, high effort |
| Technology | 28-nm FD-SOI, typical corner, 0.85 V, 25 °C |
| Clock | 4 ns for the main results, 1.6 to 5 ns for the clock study |
| Clock uncertainty | 0.1 ns |
| Input and output delay | 20 % of the clock period |
| Wiring | Estimated by the tool from the physical library |

All designs use the same script and settings. The script stops if a module is missing, because the tool would otherwise replace it by an empty box and report an area that is too small.

**Equal throughput.** All three arrays accept one column per cycle. An array that needs two cycles for the same work could look smaller without being better.

**Why 4 ns.** At a very short clock period the tool enlarges gates on the critical path, and the area then depends mostly on timing. At 4 ns all designs meet timing, so the area reflects the structure. The clock study shows what happens at shorter periods.

## 6. Power

Power depends on how often the signals switch. Three sources of this activity were compared:

| Source | Classical | FIP | FFIP |
|---|---:|---:|---:|
| Default assumption of the tool | 14.68 mW | 14.50 mW | 14.72 mW |
| Netlist simulation without delays | 15.05 mW | 11.91 mW | 16.53 mW |
| **Netlist simulation with delays** | **29.62 mW** | **20.85 mW** | **22.67 mW** |

The paper uses the last one:

1. Genus writes the netlist and the delay of every gate and wire.
2. Cadence Xcelium simulates 400 columns of random data with these delays. All 6400 outputs are compared with the expected values.
3. The switching of every net during the 400 columns is written to a file. The time in which alpha is prepared is excluded.
4. Genus calculates the power from this file.

With delays, the inputs of an adder or multiplier do not arrive at the same time, so internal nodes switch several times in one cycle. This is called glitching, and the other two sources do not include it.

## 7. Place and route

Cadence Innovus, the same script for the three exact arrays: placement at a starting density of 70 %, clock tree, routing, and extraction of the wire resistance and capacitance. The routed netlist is simulated again with the extracted delays (6400 outputs, all correct), and the power is calculated from this simulation. The layouts have no power grid.

## 8. Checks

| Check | Result |
|---|---|
| Exact RTL arrays against the Python reference | all outputs equal |
| Synthesized netlists, all 18 designs | 6400 of 6400 outputs as expected, each |
| Routed netlists, three exact arrays | 6400 of 6400 outputs correct, each |
| Exact integer network against the original network | ResNet-8: same accuracy. ResNet-20: 9160 and 9162 correct images |
| RMSE of FFIP with a fresh sum in every column against FIP | equal (145.53) |
