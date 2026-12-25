# Results explained in detail

This page goes through every result figure of the project. For each one it states the question, the test, how to read the plot, the numbers, what they mean, and why they come out that way. All logged values are in [FULL_RESULTS.md](FULL_RESULTS.md). The terms are explained in the [FAQ](FAQ.md#terms).

**Contents**

1. [The result in one page](#1-the-result-in-one-page)
2. [How the figures are connected](#2-how-the-figures-are-connected)
3. [Fig. 5: can the error be predicted?](#3-fig-5-can-the-error-be-predicted)
4. [Fig. 6: does the hardware show the same error?](#4-fig-6-does-the-hardware-show-the-same-error)
5. [Fig. 7: do neural networks still work?](#5-fig-7-do-neural-networks-still-work)
6. [Fig. 8: can site D be rescued?](#6-fig-8-can-site-d-be-rescued)
7. [Fig. 9: what do the exact arrays cost?](#7-fig-9-what-do-the-exact-arrays-cost)
8. [After place and route](#8-after-place-and-route)
9. [Fig. 10: which design should be chosen?](#9-fig-10-which-design-should-be-chosen)
10. [Three designs followed through all tests](#10-three-designs-followed-through-all-tests)
11. [Conclusions and limits](#11-conclusions-and-limits)

---

## 1. The result in one page

An array for matrix multiplication can be made cheaper in two ways. The Fast Inner Product (FIP) needs about half the multipliers and stays exact. Approximate adders are simpler and make small errors. This project puts both together and asks where the approximate adders may go.

FIP has three groups of adders that could be approximate:

| Site | Where | What happens to an error |
|---|---|---|
| **D** | the two sums before the multiplier | it is multiplied by the other sum |
| **E** | the subtraction of alpha and beta after the multiplier | it is only added to the output |
| **XI** | the additions that build alpha | it is only added, but every output of the row gets the same error |

What we found at 16×16, 28 nm and 250 MHz:

| Question | Answer |
|---|---|
| How much does exact FIP save? | 14.2 % area and 29.6 % power. After place and route the power saving is 33.8 % |
| Can D be approximate? | No. One approximate bit costs 2.35 points (ResNet-8) and 1.42 points (ResNet-20) |
| Can E be approximate? | Yes, 8 bits without a measurable loss |
| How much does E save on top of FIP? | 1.2 % power with 8 bits, 1.6 % with 10 bits |
| Can the error be calculated in advance? | Yes, within 0.2 % for the real adder |
| Is FFIP useful in a chip? | Only at high clock rates. At 250 MHz it is 6.6 % larger than the classical array |

**The saving comes from FIP, not from approximation.** The place where approximation is safe has few adders. The place with many adders cannot tolerate it.

---

## 2. How the figures are connected

```mermaid
flowchart LR
  A["Fig. 5<br/>Predict the error"] --> B["Fig. 6<br/>Confirm it in RTL"]
  B --> C["Figs. 7, 8<br/>Effect on accuracy"]
  C -->|accuracy| E["Fig. 10<br/>Choose a design"]
  D["Fig. 9<br/>Cost of the exact arrays"] -->|power| E
```

Figures 5 to 8 are about error. Figure 9 is about cost and contains no approximation. Figure 10 needs both.

---

## 3. Fig. 5: can the error be predicted?

![Error model](../figures/results/fig05_error_model.png)

**Question.** If we know the error of one adder, can we calculate the error at the output of the array without simulating it?

**Test.** An error is added at one place of a Python model. The spread of the output error is measured and compared with a formula.

### 3.1 Panel (a): random errors at different places

*How to read it.* The horizontal axis is the predicted spread and the vertical axis the measured one. A point on the diagonal is a perfect prediction.

| Test | K | Largest error | Probability | D, predicted | D, measured | E, predicted | E, measured | D / E |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 4 | 2 | 0.5 | 29.34 | 29.45 | 1.58 | 1.59 | 19 |
| 2 | 8 | 2 | 0.5 | 41.49 | 41.47 | 1.58 | 1.58 | 26 |
| 3 | 8 | 1 | 1.0 | 37.09 | 36.97 | 1.41 | 1.41 | 26 |
| 4 | 8 | 4 | 0.25 | 50.86 | 51.02 | 1.94 | 1.94 | 26 |
| 5 | 6 | 3 | 0.5 | 49.17 | 49.25 | 2.16 | 2.18 | 23 |

*What it shows.* All points are on the diagonal. The largest difference over all places is 1.21 %. The same injected error is 19 to 26 times larger at the output when it enters at D.

*The calculation for test 2, step by step.*

- The injected error takes the values ±1 and ±2 with probability 0.5 in total. Its variance is `s² = 0.5 · (1+4+4+1)/4 = 1.25`.
- The inputs are integers from −16 to 15. The mean square of a sum of two of them is `E[q²] = 171.5`.
- **At D** there are `K = 8` approximate sums in one output, and each error is multiplied by the opposite sum. The variance is `8 · 1.25 · 171.5 = 1715`. The case of both sums being wrong adds `4 · 1.25² = 6.25`. The spread is `√1721.25 = 41.49`.
- **At E** there are two approximate subtractions and nothing is multiplied. The variance is `2 · 1.25 = 2.5` and the spread is `1.58`.

The factor of 26 is therefore the size of the opposite sum together with the number of adders. For independent errors it does not depend on their size.

### 3.2 Panel (b): an error that stays in a register

*How to read it.* The horizontal axis is the output column. One line is an error that stays in the FFIP register, the other a fresh sum in every column.

| Column | 1 | 2 | 4 | 8 | 16 | 32 | 63 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Kept in the register, measured | 41.2 | 59.1 | 82.7 | 119.1 | 172.2 | 246.4 | 362.7 |
| Kept in the register, predicted | 41.5 | 58.8 | 83.4 | 118.8 | 170.4 | 247.5 | 364.5 |
| Fresh sum in every column | 41.5 | 41.0 | 41.7 | 41.6 | 41.7 | 41.5 | 41.3 |

*What it shows.* FIP calculates a new sum for every column, so its error stays the same. FFIP adds the column difference to the old sum, so the old error remains and a new one is added. After `n` updates the variance is `n` times larger and the spread `√n` times. After 63 updates it is almost nine times the first value.

### 3.3 Panel (c): the real adder

Random errors are only a model. The error of the lower-part OR adder (LOA) depends on the bits of its inputs, and its mean is not zero but +0.25.

| Approximate bits at D | 2 | 4 | 6 | 8 |
|---|---:|---:|---:|---:|
| Simulated RMSE | 148.0 | 595.1 | 2,607 | 4,367 |
| Formula with the exact statistics of the LOA | 147.9 | 595.2 | 2,605 | 4,372 |
| Simple formula with independent errors | 143.1 | 591.0 | 2,420 | 5,155 |

*What it shows.* The exact formula is within 0.2 %. The simple one is up to 18 % off, because it ignores that the error and the operands are related. It still puts the sites in the correct order.

### 3.4 Panel (d): another algorithm

Karatsuba multiplication also adds numbers before it multiplies them. With the same random error, the RMSE is 688.7 before the multiplier, 17.9 in the middle term and 1.1 at the output. The order is the same as in FIP. The rule "do not approximate before the multiplier" is therefore not limited to one algorithm.

**Conclusion of Fig. 5.** The output error can be calculated before a circuit exists, and the calculation already says that D is the wrong place.

---

## 4. Fig. 6: does the hardware show the same error?

![RTL error](../figures/results/fig06_rtl_error.png)

**Question.** Does the SystemVerilog design behave as the formula says?

**Test.** The LOA is placed at one site of the array. The array has `M = 4` rows and `K = 8`. Random numbers from −64 to 63 are streamed through it for 400 columns with six seeds, which gives 9600 outputs for each setting. All exact designs match the reference in every output.

### 4.1 Panel (a): error at each site

*How to read it.* The horizontal axis is the number of approximate bits `L`. The vertical axis is the RMSE on a logarithmic scale.

| Site | L = 2 | L = 4 | L = 6 | L = 8 |
|---|---:|---:|---:|---:|
| E, FIP and FFIP | 1.8 | 6.7 | 26.3 | 97.3 |
| XI, FIP and FFIP | 1.8 | 9.3 | 29.6 | 130.1 |
| D in FIP | 145.5 | 620.1 | 2,687 | 4,414 |
| D in FFIP, never re-seeded | 57,370 | 42,670 | 45,541 | 5,481 |

*Observations.*

1. **D with 2 bits is worse than E with 8 bits** (145.5 against 97.3).
2. **Each two extra bits make the error about four times larger**, because the largest error of the LOA doubles with every bit. At D the last step is smaller, because the operands here fill only 7 of the 9 bits.
3. **E and XI are close.** In this array XI has four approximate additions per alpha value and E has two. For independent errors we expect a ratio of `√(4/2) = 1.41`. At `L = 8` it is 1.34.
4. **E and XI give identical numbers in FIP and FFIP.** Both are outside the register loop, so the choice of algorithm cannot affect them. This is a useful check of the test itself.
5. **D in FFIP fails completely.** The next part explains why.

### 4.2 Why FFIP fails without re-seeding

In FIP every column starts with new operands, and the LOA has a mean error of only +0.25. In FFIP the adder works on its own earlier result. We followed a single register over 400 columns in 20,000 random streams, without re-seeding:

| Column | 1 | 4 | 16 | 64 | 100 | 200 | 400 |
|---|---:|---:|---:|---:|---:|---:|---:|
| L = 2: mean error | 0.25 | 1.55 | 7.56 | 31.58 | 49.59 | 99.41 | 199.61 |
| L = 2: spread | 0.97 | 2.36 | 4.60 | 9.00 | 11.22 | 15.87 | 22.35 |
| L = 2: overflow | 0 % | 0 % | 0 % | 0 % | 0 % | 0 % | 16.0 % |
| L = 6: mean error | 0.23 | 1.31 | 7.49 | 32.07 | 49.48 | 100.35 | 199.07 |
| L = 6: overflow | 0 % | 0 % | 0.5 % | 10.6 % | 18.7 % | 35.8 % | 53.3 % |
| L = 8: mean error | 0.21 | −3.78 | −0.23 | 0.23 | −0.11 | −0.21 | −0.38 |

Three effects explain the values of FFIP:

1. **Drift.** For `L = 2, 4, 6` the stored sum moves up by about 0.5 in every column after the first. This is twice the mean error of the adder with fresh operands, because the low bits of the stored value are no longer random. After 200 columns both sums of a product are about 100 too large. Four such products give an output error of about `4 · 100 · 100 = 40,000`. The measured mean over all 400 columns is 40,039. Most of the error is therefore a shift and not noise.
2. **Overflow.** The register has 9 bits and holds −256 to 255. When the drift and the spread leave this range, the value wraps around and is useless. At `L = 2` this begins only after about 300 columns. At `L = 6` it affects more than half of the streams at the end.
3. **No drift at `L = 8`.** Only the top bit of the 9-bit adder is exact there. The error is large but does not move in one direction. This is why the last value in the table above, 5,481, is *smaller* than the others.

So the row for FFIP does not rise with `L` as the other rows do. Data: `results/model/ffip_drift.csv`.

### 4.3 Panel (b): the remedy

FFIP can load a fresh sum at any column, because it already needs this for column 0. We use the same path every `R` columns. No extra hardware is needed in the data path.

| Re-seeding interval R | 1 | 4 | 16 | 64 | never |
|---|---:|---:|---:|---:|---:|
| RMSE, L = 2 | 145.5 | 302.2 | 849.5 | 3,504 | 57,370 |
| RMSE, L = 4 | 620.1 | 1,166 | 2,397 | 6,238 | 42,670 |

*What it shows.* A shorter interval gives a smaller error. With `R = 1` the result is exactly that of FIP, as it must be. With `R = 64` the error at `L = 2` is still 16 times smaller than without re-seeding. The black crosses are the formula and agree with the simulation.

**Conclusion of Fig. 6.** The hardware follows the formula. FFIP has an extra problem that FIP does not have, and re-seeding limits it.

---

## 5. Fig. 7: do neural networks still work?

![Network accuracy](../figures/results/fig07_network_accuracy.png)

**Question.** An RMSE of 97 or 145 is only a number. What does it do to a real application?

**Test.** Trained 8-bit ResNet-8 and ResNet-20 classify all 10,000 CIFAR-10 test images. Every convolution and fully connected layer uses FIP arithmetic. One site is approximate in *all* layers. The networks are not retrained. Without approximation they reach 85.38 % and 91.60 %. Guessing gives 10 %.

*How to read it.* The horizontal axis is `L`, the vertical axis the accuracy. The gray line is the exact network and the dotted line is guessing.

| Network | Site | L=1 | L=2 | L=3 | L=4 | L=6 | L=8 | L=10 | L=12 | L=14 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ResNet-8 | D | 83.03 | 82.64 | 81.05 | 76.40 | – | 11.29 | – | – | – |
| | XI | – | 85.46 | – | 85.71 | 85.27 | 81.76 | 29.80 | – | – |
| | E | – | 85.33 | – | 85.34 | – | 85.38 | 84.74 | 70.64 | 12.83 |
| ResNet-20 | D | 90.18 | 90.05 | 89.13 | 87.30 | – | 10.23 | – | – | – |
| | XI | – | 91.53 | – | 91.59 | 91.48 | 90.24 | 39.14 | – | – |
| | E | – | 91.57 | – | 91.56 | – | 91.55 | 91.25 | 85.76 | 19.28 |

A dash means that the setting was not run.

### 5.1 Site E: safe up to 8 bits

At `L = 8` ResNet-8 classifies the same number of images correctly as before, and ResNet-20 loses 0.05 points. The 95 % intervals are −0.18 to +0.18 and −0.18 to +0.08 points, so no change can be measured. At `L = 10` the loss is small but real: 0.64 and 0.35 points. At `L = 12` it is 14.74 and 5.84 points, and at `L = 14` the networks fail.

### 5.2 Site XI: safe up to 6 bits

At `L = 8` XI already loses 3.62 and 1.36 points, although its RMSE in Fig. 6 was close to that of E. There are two reasons:

- **More additions.** In the small RTL array alpha needs four additions. In a network layer an inner product is much longer, and alpha needs `K/2` additions. E always has two.
- **The error is the same along a row.** One wrong alpha shifts all outputs of a row by the same amount. These errors do not average out in the following layer.

### 5.3 Site D: not usable

A single approximate bit costs 2.35 and 1.42 points. At `L = 4` it is 8.98 and 4.30 points. At `L = 8` both networks are guessing. The setting `L = 8` is the clearest comparison in the project: the same adder with the same number of approximate bits costs nothing measurable at E and destroys the network at D.

### 5.4 Is this a property of the LOA?

Two other simple adders were tested to find out. *Truncation* sets the low bits to zero. *Pass one input* copies the low bits of one operand.

| Site | Adder | ResNet-8 | ResNet-20 |
|---|---|---:|---:|
| E, 8 bits | LOA | 85.38 | 91.55 |
| | Truncation | 85.02 | 91.36 |
| | Pass one input | 85.39 | 91.57 |
| D, 1 bit | LOA | 83.03 | 90.18 |
| | Truncation | 54.49 | 74.06 |
| | Pass one input | 63.85 | 77.36 |

At E all three are safe with 8 bits. At D all three lose too much with one bit, and the LOA is the best of them. **The place matters more than the type of adder.**

### 5.5 One value that goes up

ResNet-8 with XI and `L = 4` reaches 85.71 %, which is 0.33 points *above* the exact network (95 % interval +0.14 to +0.52, p = 0.001). Chance alone is an unlikely explanation for this single value. We tested about 100 settings, however, and ResNet-20 does not show the effect. We do not claim that approximation improves a network.

**Conclusion of Fig. 7.** The order of the sites from the formula also holds in the application: E is safe, XI is safe with fewer bits, and D is not safe.

---

## 6. Fig. 8: can site D be rescued?

![Site D in networks](../figures/results/fig08_site_D_in_networks.png)

**Question.** D has 256 of the adders at 16×16, so it offers the largest saving. Can it be used in a limited way?

### 6.1 Panel (a): re-seeding FFIP

Top-1 accuracy in percent:

| | R = 1 (same as FIP) | R = 4 | R = 16 | R = 64 |
|---|---:|---:|---:|---:|
| ResNet-8, L = 1 | 83.03 | 29.47 | 10.01 | 9.99 |
| ResNet-8, L = 2 | 82.64 | 33.08 | 10.00 | 10.00 |
| ResNet-20, L = 1 | 90.18 | 59.24 | 10.00 | 10.00 |
| ResNet-20, L = 2 | 90.05 | 62.41 | 10.56 | 10.00 |

Re-seeding reduced the RMSE strongly in Fig. 6, but a network needs more than that. A few columns between two fresh sums are already too many. Even `R = 1` loses more than one point.

### 6.2 Panel (b): only one approximate layer

Here D is approximate with `L = 8` in a single layer of ResNet-20. The other 19 layers are exact. The table gives the loss in points on the first 2000 images.

| Layer | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Loss | 82.40 | 12.20 | 81.50 | 16.05 | 72.45 | 53.50 | 20.45 | 49.55 | 45.50 | 8.20 |

| Layer | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Loss | 5.90 | 32.40 | 9.75 | 27.85 | 37.35 | 32.10 | 24.20 | 50.50 | 17.25 | 25.00 |

The loss is between 5.90 and 82.40 points. The first layer is the most sensitive. No layer can be approximate at this setting.

**Conclusion of Fig. 8.** Neither re-seeding nor choosing single layers makes D usable. These adders must stay exact.

---

## 7. Fig. 9: what do the exact arrays cost?

![Area and power](../figures/results/fig09_area_power.png)

**Question.** Is FIP worth building at all, and at which speed and size?

**Test.** The classical, FIP and FFIP arrays are synthesized with the same script and settings. All three accept one column in every cycle, so they do the same work: 64 billion multiply-add operations per second at 16×16 and 250 MHz. No approximation is used here.

### 7.1 Panel (a): where the area goes

| µm² | Classical | FIP | FFIP | FIP change | FFIP change |
|---|---:|---:|---:|---:|---:|
| Arithmetic cells | 31,234 | 29,185 | 29,258 | −6.6 % | −6.3 % |
| Registers | 8,308 | 6,795 | 12,653 | −18.2 % | +52.3 % |
| Other cells | 13,168 | 9,193 | 15,170 | −30.2 % | +15.2 % |
| Wiring (estimate) | 20,280 | 17,450 | 20,714 | −14.0 % | +2.1 % |
| **Total** | **72,991** | **62,624** | **77,795** | **−14.2 %** | **+6.6 %** |
| Flip-flops | 3,428 | 2,839 | 5,286 | −17.2 % | +54.2 % |

**Why does the arithmetic area fall by only 6.6 % with 44 % fewer multipliers?**

- The main multipliers of FIP are 9 bits wide, not 8. Counted in single-bit products, FIP has `128·81 + 16·64 = 11,392` and the classical array `256·64 = 16,384`. That is 30 % fewer, not 44 %.
- FIP has 256 extra adders before the multipliers.
- The synthesis tool merges the multipliers and the adders of the classical array into one compact structure. In FIP the first sums must be finished before the multiplication starts.

**Where does the rest of the saving come from?** FIP has half as many PEs in a row. The inputs must be delayed by one cycle from PE to PE, so a shorter row needs fewer delay registers. There is also less wiring.

**Why is FFIP larger?** It stores both sums of every product: `16 rows · 8 products · 2 sums · 9 bits = 2304` flip-flops. The synthesized array has 2447 more than FIP; the rest are alignment registers and counters. On an FPGA there are unused registers beside every multiplier. In standard cells they must be paid for.

### 7.2 Panel (b): power depends on how it is measured

| mW | Classical | FIP | FFIP | FIP change | FFIP change |
|---|---:|---:|---:|---:|---:|
| Default activity of the tool | 14.68 | 14.50 | 14.72 | −1.3 % | +0.3 % |
| Simulated, no delays | 15.05 | 11.91 | 16.53 | −20.8 % | +9.9 % |
| **Simulated, with delays** | **29.62** | **20.85** | **22.67** | **−29.6 %** | **−23.5 %** |
| With delays / no delays | 1.97 | 1.75 | 1.37 | | |

- With the *default activity* the tool only assumes how often signals switch. The three arrays look equal, and the main result of this project would not be visible.
- *Without delays* real data is used, but all gates switch at the same moment.
- *With delays* the inputs of a gate arrive at different times. Its output then switches several times before it settles. This is called glitching, and every extra switch costs energy.

The last row shows how much the power rises when delays are included. The classical array suffers most because it has the most products in the longest chain. FFIP suffers least because its multipliers get their inputs directly from registers, which all switch together. This also explains a surprising result: FFIP is larger than the classical array but uses less power.

At 64 billion multiply-add operations per second, the energy per operation is 0.46 pJ for the classical array, 0.33 pJ for FIP and 0.35 pJ for FFIP.

### 7.3 Panel (c): clock period

| Clock period | Clock | Classical (µm²) | FIP (µm²) | FFIP (µm²) | FIP change | FFIP change |
|---:|---:|---:|---:|---:|---:|---:|
| 5.0 ns | 200 MHz | 70,538 | 62,312 | 76,665 | −11.7 % | +8.7 % |
| 4.0 ns | 250 MHz | 72,991 | 62,624 | 77,795 | −14.2 % | +6.6 % |
| 3.0 ns | 333 MHz | 74,656 | 65,558 | 78,477 | −12.2 % | +5.1 % |
| 2.5 ns | 400 MHz | 77,069 | 73,793 | 79,877 | −4.3 % | +3.6 % |
| 2.0 ns | 500 MHz | 79,875 | 75,896 | 80,678 | −5.0 % | +1.0 % |
| 1.6 ns | 625 MHz | 85,132 | 102,568 | 86,611 | **+20.5 %** | +1.7 % |

In FIP a signal passes through the first adder and the multiplier in the same cycle. At 1.6 ns this path is so tight that the tool uses many large gates, and the area rises by 35 % against 2.0 ns. FFIP has a register between the two and grows by only 7 %.

**FIP is the right choice up to 500 MHz.** At 625 MHz FFIP is better than FIP, but it is then still slightly larger than the classical array.

### 7.4 Panel (d): array size

| Size | Classical (µm²) | FIP (µm²) | FFIP (µm²) | FIP change | FFIP change |
|---|---:|---:|---:|---:|---:|
| 3×8 | 7,064 | 8,073 | 9,646 | +14.3 % | +36.6 % |
| 8×16 | 37,485 | 33,932 | 42,060 | −9.5 % | +12.2 % |
| 16×16 | 72,991 | 62,624 | 77,795 | −14.2 % | +6.6 % |

The units for alpha and beta do not grow with the number of rows, because all rows share them. In a small array this fixed cost is larger than the saving. With more rows it becomes unimportant.

Sharing is essential. With one alpha unit in every row a 16×16 FIP array would need 264 multipliers, more than the 256 of the classical array. With the shared units it needs 144. In a test at 3×8, sharing alpha made FFIP 14.4 % smaller.

**Conclusion of Fig. 9.** FIP saves area and power in arrays of about eight rows or more and up to 500 MHz.

---

## 8. After place and route

Synthesis only estimates the wires. For the three exact arrays the complete layout was made, the real wires were measured, and the simulation was repeated with their delays.

| | Classical | FIP | FFIP | FIP change | FFIP change |
|---|---:|---:|---:|---:|---:|
| Cell area (µm²) | 52,837 | 45,252 | 57,212 | −14.4 % | +8.3 % |
| Wire length (mm) | 630 | 583 | 735 | −7.4 % | +16.7 % |
| Power (mW) | 31.15 | 20.62 | 20.79 | −33.8 % | −33.3 % |

The saving does not disappear in the layout. The areas here are cell areas without wiring and must be compared with the cell area after synthesis (−14.3 % for FIP), not with the total.

FFIP uses almost the same power as FIP after the layout. It still needs 26 % more cell area.

---

## 9. Fig. 10: which design should be chosen?

![Power against accuracy](../figures/results/fig10_power_vs_accuracy.png)

**Question.** Which design uses little power and keeps the accuracy?

*How to read it.* Every point is one complete 16×16 design. Further left is less power, further down is less accuracy loss. The best designs are at the **lower left**. In the gray band the loss is at most one point. The vertical axis is linear up to one point and logarithmic above it.

The step from the classical array (29.62 mW) to exact FIP (20.85 mW) has no accuracy loss. It is the largest saving in the figure.

### 9.1 Approximate designs against exact FIP

| Design | Area | Power | Loss, ResNet-8 | Loss, ResNet-20 | Within one point? |
|---|---:|---:|---:|---:|---|
| FIP, E, L = 8 | +0.0 % | −1.2 % | 0.00 | 0.05 | yes |
| **FIP, E, L = 10** | **−0.2 %** | **−1.6 %** | **0.64** | **0.35** | **yes** |
| FIP, XI, L = 8 | −0.1 % | −0.3 % | 3.62 | 1.36 | no |
| FIP, D, L = 2 | −1.0 % | −6.7 % | 2.74 | 1.55 | no |
| FIP, MARLIN 8 | +1.4 % | +5.6 % | −0.07 | 0.01 | yes |
| FIP, MARLIN 26 | −2.8 % | −0.7 % | 0.13 | 1.15 | no |
| FIP, MARLIN 32 | +0.7 % | +4.5 % | 6.33 | 43.70 | no |
| FIP, MARLIN 47 | −7.0 % | −5.3 % | 7.04 | 47.33 | no |

**The best approximate design inside the limit saves 1.6 %.** The reason is the number of adders:

| Site | Hardware at 16×16 | Saves much? | Safe? |
|---|---|---|---|
| D | 256 adders of 9 bits, all active in every cycle | yes | no |
| E | 32 adders of 28 bits | no | yes |
| XI | one shared unit, active only before streaming | no | up to 6 bits |

XI saves almost nothing because the alpha unit works only once per run. Making it approximate does not change the power while the columns are streamed.

### 9.2 Comparison with approximate multipliers

MARLIN is a published approximate multiplier. A higher level is a stronger approximation. The same multiplier was placed in the classical array and in FIP.

| Level | Classical (µm²) | FIP (µm²) | Change | Classical (mW) | FIP (mW) | Change | ResNet-20, classical | ResNet-20, FIP |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 89,172 | 63,475 | −28.8 % | 23.96 | 22.01 | −8.2 % | 91.54 | 91.59 |
| 26 | 82,877 | 60,879 | −26.5 % | 23.16 | 20.71 | −10.6 % | 91.13 | 90.45 |
| 32 | 88,019 | 63,059 | −28.4 % | 23.59 | 21.78 | −7.7 % | 88.98 | 47.90 |
| 47 | 78,071 | 58,267 | −25.4 % | 21.66 | 19.74 | −8.9 % | 88.63 | 44.27 |

- At every level FIP is smaller and uses less power, because it has half as many of these multipliers in the main path.
- At levels 32 and 47 the accuracy of FIP collapses, while the classical array loses about three points. The error of MARLIN depends on its inputs. In FIP the inputs are sums, which are distributed differently from the original numbers. **An approximate multiplier must be tested with the data of the real application.** An error measured in one array cannot be transferred to another.
- MARLIN multiplies 9-bit numbers. The classical array needs only 8 bits, so the comparison is not fully equal.

**Conclusion of Fig. 10.** Use exact FIP. If a further 1 to 2 % is worth the effort, approximate E and nothing else.

---

## 10. Three designs followed through all tests

| | D, L = 2 | E, L = 8 | XI, L = 8 |
|---|---|---|---|
| Error in RTL (RMSE, Fig. 6) | 145.5 | 97.3 | 130.1 |
| Accuracy loss, ResNet-8 / ResNet-20 (Fig. 7) | 2.74 / 1.55 points | 0.00 / 0.05 points | 3.62 / 1.36 points |
| Power saving over exact FIP (Fig. 10) | 6.7 % | 1.2 % | 0.3 % |
| Decision | rejected, too inaccurate | accepted | rejected, too inaccurate |

The RMSE column needs care. It comes from a small array with random inputs and shows the trend. It cannot be converted directly into accuracy: XI has a smaller RMSE than D here but loses more accuracy in ResNet-8, because the rows in a network are much longer.

---

## 11. Conclusions and limits

1. **Use exact FIP** for arrays of about eight rows or more, up to 500 MHz.
2. **Use FFIP only at higher clock rates.** Its registers cost area in a chip.
3. **Keep the adders before the multiplier exact.**
4. **The adders after the multiplier can have 8 approximate bits**, but the extra saving is about 1 %.
5. **Measure power with real delays.** The default estimate of the tool shows no difference between the arrays.

What was not tested:

- Only two small networks and one dataset were used, without retraining. Retraining might recover a part of the accuracy.
- Power was measured with random inputs, at one process corner, voltage and temperature.
- The layouts have no power grid, and memories are not included.
- Arrays larger than 16×16 were not synthesized.
- Beta stayed exact in all tests.
