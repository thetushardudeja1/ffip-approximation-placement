# Where Should Approximation Live? Placement in Restructured Matrix-Multiply Accelerators

**Authors:** Tushar Dudeja, Ragunath G, Vellore Institute of Technology (VIT)
**Tools:** SystemVerilog RTL, Cadence Xcelium and Genus (28 nm FD-SOI), cocotb + Icarus Verilog, PyTorch

> **Publication status: under review at IEEE.** A manuscript reporting this work by Tushar Dudeja and Ragunath G has been submitted to *IEEE Transactions on Circuits and Systems I: Regular Papers (TCAS-I)* and is currently under peer review.
>
> This work has been submitted to the IEEE for possible publication. Copyright may be transferred without notice, after which this version may no longer be accessible.
>
> The figures, tables and summary results here are shared by the authors under IEEE's policy permitting authors to post their own work on a personal website or public repository. Please cite the published article once it appears; until then, contact the authors before reusing any material.

Fast Inner Product (FIP) and its streaming form FFIP rewrite matrix multiplication
so that the main datapath needs about half the multiplications, at the cost of
pre-adders and correction terms. FFIP had only been built on FPGA. This project
asks two questions:

1. **Where can approximate arithmetic go in these restructured datapaths?**
2. **Does the algebra still pay off in an ASIC?**

---

## 1. Placement decides the damage

An error added before a multiplication (in a **pre-adder**) is multiplied by the
other operand, so it is amplified. An error in a **correction term** or the
accumulator is only added. An approximation of the same strength can therefore be
harmless at one site and destructive at another.

![Placement model](figures/01_placement_model.png)

The closed-form error model matches error injection within **1.21 %** (batch-mean
standard deviation, independent zero-mean injection).

### In real RTL with a real approximate adder

Lower-part-OR adders were placed at each site of the synthesizable array, and the
array was simulated against a bit-exact golden model. With 4 approximated bits at
both sites, the FIP pre-adder site is **89× worse in RMSE** than the correction
site. For FFIP the gap is larger and keeps growing with problem size (next section).

![RTL site sweep](figures/03_rtl_site_sweep.png)

### In a neural network

Quantized CIFAR-10 networks (2000 test images), with every convolution and linear
layer computed through the FIP algebra and approximation applied at one site:

| Network | Exact | Correction site, 8 bits | Pre-adder site, 8 bits |
|---|---|---|---|
| ResNet-8  | 84.85 % | 85.05 % | 10.60 % |
| ResNet-20 | 91.60 % | 91.30 % | **10.40 %** |

Approximating the correction path costs almost nothing; approximating the
pre-adder collapses the network to chance.

![Network accuracy](figures/05_network_accuracy.png)

### FFIP adds a size-dependent risk

FFIP keeps its pre-adder sum in a register and updates it every output column. A
biased approximate adder there makes the stored value **drift**, so the error
grows with the number of columns instead of staying flat. Re-seeding the
recurrence bounds the drift.

![Recurrence growth](figures/02_recurrence_growth.png)

The same placement asymmetry also appears in a second restructured algebra
(Karatsuba matrix multiplication), which suggests it is a property of this class
of algebra rather than of FFIP alone.

![Karatsuba transfer](figures/09_karatsuba_transfer.png)

---

## 2. In an ASIC, FIP wins and FFIP's recurrence costs it

Equal-throughput arrays (one output column per cycle), M = K = 16, synthesized in
28 nm FD-SOI at a non-binding 4.0 ns clock, with power from simulated switching
activity (VCD), not statistical estimates:

| Design | Area (µm²) | Δ area | Power (mW) | Δ power |
|---|---|---|---|---|
| Classical array | 72,990.7 | — | 22.41 | — |
| **FIP** | **62,623.6** | **−14.2 %** | **18.20** | **−18.8 %** |
| FFIP | 77,794.9 | +6.6 % | 22.18 | −1.0 % |

![Area and power](figures/04_asic_area_power.png)

**Why FFIP loses here:** its registered recurrence adds 2,447 flip-flops over FIP
(the RTL predicts 2,304), and that register area is almost the whole gap. The
arithmetic area is nearly the same in all three designs, because the synthesizer
already merges the classical multiplies into carry-save trees. On an FPGA those
registers come free with every DSP block and lookup table, which is why FFIP's
trade pays off there and not in an ASIC.

![Area breakdown](figures/07_area_breakdown.png)
![Area scaling](figures/06_area_scaling.png)

Note that statistical activity estimates put all three designs within 1.5 % of
each other in power; only simulated activity revealed the 18.8 % difference.

### Composing with approximate multipliers

Placing MARLIN's approximate 9×9 multipliers (Guella et al., TCAS-I 2024) inside
FIP instead of a classical array gives a **25–29 % smaller** design that is also
**1.5–1.8× more accurate** at the same approximation level, because FIP needs half
as many multipliers.

![MARLIN composition](figures/10_marlin_composition.png)

---

## Architecture and method

![PE microarchitecture](figures/M02_pe_microarchitecture.png)
![Array architecture](figures/M03_array_architecture.png)
![Evaluation flow](figures/12_evaluation_flow.png)

## Repository contents

```
figures/   result, architecture and method figures (PNG)
data/      the data behind the figures (CSV); the "source" column says where each value comes from
```

RTL, synthesis scripts and the manuscript are not included.

## Limitations

- Area and power are synthesis estimates (Genus with placement-aware wire models),
  not post-route results.
- Network accuracy uses a 2000-image CIFAR-10 subset.
- One technology (28 nm FD-SOI) and one array family.

## License

All rights reserved. Shared for reference; contact the authors for reuse.
