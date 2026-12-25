# Results, figure by figure

RMSE is the root mean squared output error. Top-1 accuracy is the share of images classified correctly; guessing gives 10 %. Loss is in percentage points against the exact network.

The figures follow one chain: the model predicts the error (Fig. 5), RTL simulation confirms it (Fig. 6), networks show its effect on accuracy (Figs. 7 and 8), synthesis gives the cost of the exact arrays (Fig. 9), and Fig. 10 combines accuracy and power.

## Fig. 5: error model

![](../figures/results/fig05_error_model.png)

- (a) Predicted and measured deviation for random errors agree within 1.21 %. The same error is 19 to 26 times larger at the output when it enters at D than at E.
- (b) An error kept in a register grows over the columns. A fresh error does not.
- (c) For the real LOA the model with exact moments is within 0.2 % of simulation.
- (d) Karatsuba multiplication shows the same order: an error before the multiplier is the largest.

Data: `figures/data/`, `results/model/loa_model.csv`

## Fig. 6: RTL simulation

![](../figures/results/fig06_rtl_error.png)

`M=4, K=8`, 400 columns, 9600 outputs per point. RMSE:

| Site | L=2 | L=4 | L=6 | L=8 |
|---|---|---|---|---|
| E | 1.8 | 6.7 | 26.3 | 97.3 |
| XI | 1.8 | 9.3 | 29.6 | 130.1 |
| D in FIP | 145.5 | 620.1 | 2687 | 4414 |
| D in FFIP, no re-seeding | 57,370 | 42,670 | 45,541 | 5481 |

With `L=2`, re-seeding FFIP every 1, 4, 16 or 64 columns gives 145.5, 302, 850 and 3504. In FFIP without re-seeding the 9-bit register overflows, so the error no longer follows `L`.

Data: `results/rtl/sweep.csv`

## Fig. 7: network accuracy

![](../figures/results/fig07_network_accuracy.png)

8-bit ResNet-8 and ResNet-20 on all 10,000 CIFAR-10 test images, without retraining. The exact networks reach 85.38 % and 91.60 %.

| Site | L | ResNet-8 | ResNet-20 |
|---|---|---|---|
| E | 8 | 85.38 | 91.55 |
| E | 10 | 84.74 | 91.25 |
| XI | 8 | 81.76 | 90.24 |
| D | 1 | 83.03 | 90.18 |
| D | 8 | 11.29 | 10.23 |

Data: `results/network/summary.csv`, `paired_stats.csv`, and the prediction for every image in the `.npz` files

## Fig. 8: site D in the networks

![](../figures/results/fig08_site_D_in_networks.png)

- (a) Re-seeding FFIP every 4 columns with `L=1` still leaves only 29.47 % and 59.24 % accuracy.
- (b) Approximating D (`L=8`) in a single layer of ResNet-20 costs 5.9 to 82.4 points (first 2000 images).

## Fig. 9: exact arrays

![](../figures/results/fig09_area_power.png)

- (a) FIP saves registers, wiring and other cells more than arithmetic. FFIP has 2447 more flip-flops than FIP.
- (b) The default activity of the tool shows no difference between the arrays. Simulation with delays includes glitches and gives 29.62, 20.85 and 22.67 mW.
- (c) FIP is the smallest array down to a 2-ns period. At 1.6 ns it is 20.5 % larger than classical.
- (d) FIP is 14.3 % larger at 3×8, 9.5 % smaller at 8×16 and 14.2 % smaller at 16×16.

After place and route:

| | Classical | FIP | FFIP |
|---|---|---|---|
| Cell area (µm²) | 52,837 | 45,252 | 57,212 |
| Wire length (mm) | 630 | 583 | 735 |
| Power (mW) | 31.15 | 20.62 | 20.79 |

Data: `results/synth/`

## Fig. 10: power against accuracy loss

![](../figures/results/fig10_power_vs_accuracy.png)

Each point is one 16×16 design. Lower left is better, and the gray band is a loss of at most one point. The best approximate setting in the band is E with `L=10`: 1.6 % less power than exact FIP. With the same MARLIN multiplier, FIP uses 8 to 11 % less power and 25 to 29 % less area than the classical array.

## Limits

- Two small networks and one dataset, without retraining.
- Power with random inputs, at one corner (0.85 V, 25 °C).
- Layouts without a power grid; memories are not included.
- MARLIN multiplies 9-bit numbers although the classical array needs only 8.
