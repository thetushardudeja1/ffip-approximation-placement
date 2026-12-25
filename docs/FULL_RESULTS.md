# All logged results
This file is written by `docs/make_tables.py` from the files in `results/` and `figures/data/`. Do not edit it by hand.
For an explanation of each figure read [RESULTS.md](RESULTS.md). The terms are explained in [FAQ.md](FAQ.md#terms).

1. [Error model](#1-error-model)
2. [RTL simulation](#2-rtl-simulation)
3. [Neural networks](#3-neural-networks)
4. [Synthesis and power](#4-synthesis-and-power)
5. [Place and route](#5-place-and-route)

## 1. Error model

### 1.1 Random errors: predicted and measured standard deviation
Each row is the mean of five seeds with 400 trials. "Size" is the largest injected error and "Prob." its probability.

| Injection point | K | Size | Prob. | Predicted | Measured | Difference |
|---|---:|---:|---:|---:|---:|---:|
| D (before the multiplier) | 4 | 2 | 0.5 | 29.34 | 29.45 | +0.39 % |
| E (alpha and beta) | 4 | 2 | 0.5 | 1.58 | 1.59 | +0.33 % |
| XI (alpha only) | 4 | 2 | 0.5 | 1.12 | 1.12 | +0.33 % |
| Output | 4 | 2 | 0.5 | 1.12 | 1.12 | +0.25 % |
| D (before the multiplier) | 8 | 2 | 0.5 | 41.49 | 41.47 | -0.04 % |
| E (alpha and beta) | 8 | 2 | 0.5 | 1.58 | 1.58 | +0.02 % |
| XI (alpha only) | 8 | 2 | 0.5 | 1.12 | 1.13 | +0.66 % |
| Output | 8 | 2 | 0.5 | 1.12 | 1.12 | -0.21 % |
| D (before the multiplier) | 8 | 1 | 1.0 | 37.09 | 36.97 | -0.34 % |
| E (alpha and beta) | 8 | 1 | 1.0 | 1.41 | 1.41 | -0.08 % |
| XI (alpha only) | 8 | 1 | 1.0 | 1.00 | 1.00 | -0.02 % |
| Output | 8 | 1 | 1.0 | 1.00 | 1.00 | -0.00 % |
| D (before the multiplier) | 8 | 4 | 0.25 | 50.86 | 51.02 | +0.33 % |
| E (alpha and beta) | 8 | 4 | 0.25 | 1.94 | 1.94 | +0.35 % |
| XI (alpha only) | 8 | 4 | 0.25 | 1.37 | 1.39 | +1.21 % |
| Output | 8 | 4 | 0.25 | 1.37 | 1.37 | -0.04 % |
| D (before the multiplier) | 6 | 3 | 0.5 | 49.17 | 49.25 | +0.18 % |
| E (alpha and beta) | 6 | 3 | 0.5 | 2.16 | 2.18 | +0.87 % |
| XI (alpha only) | 6 | 3 | 0.5 | 1.53 | 1.53 | +0.16 % |
| Output | 6 | 3 | 0.5 | 1.53 | 1.53 | +0.04 % |

### 1.2 Real lower-part OR adder at site D
`M=4, K=8`, 400 columns. R = 0 means a fresh sum in every column (FIP).

| Array | L | R | Mean, predicted | Mean, simulated | RMSE, predicted | RMSE, simulated | RMSE difference |
|---|---:|---:|---:|---:|---:|---:|---:|
| FIP | 2 | 0 | -1.75 | -1.99 | 147.9 | 148.0 | +0.08 % |
| FIP | 4 | 0 | -1.75 | -1.87 | 595.2 | 595.1 | -0.01 % |
| FIP | 6 | 0 | -1.75 | 9.09 | 2,605 | 2,607 | +0.07 % |
| FIP | 8 | 0 | -1.75 | -10.07 | 4,372 | 4,367 | -0.11 % |
| FFIP | 2 | 1 | -1.75 | -2.08 | 147.9 | 147.7 | -0.14 % |
| FFIP | 2 | 4 | -3.01 | -3.93 | 304.4 | 304.0 | -0.13 % |
| FFIP | 2 | 16 | 47.40 | 45.35 | 827.1 | 826.7 | -0.05 % |
| FFIP | 4 | 1 | -1.75 | -1.35 | 595.2 | 594.9 | -0.04 % |
| FFIP | 4 | 4 | -3.01 | -3.35 | 1,121 | 1,120 | -0.03 % |
| FFIP | 4 | 16 | 47.40 | 37.80 | 2,231 | 2,230 | -0.06 % |

### 1.3 Error kept in a register
Standard deviation at selected columns, mean of five seeds.

| Column | Kept in the register, measured | Kept in the register, predicted | Fresh sum in every column |
|---|---:|---:|---:|
| 1 | 41.2 | 41.5 | 41.5 |
| 2 | 59.1 | 58.8 | 41.0 |
| 4 | 82.7 | 83.4 | 41.7 |
| 8 | 119.1 | 118.8 | 41.6 |
| 16 | 172.2 | 170.4 | 41.7 |
| 32 | 246.4 | 247.5 | 41.5 |
| 63 | 362.7 | 364.5 | 41.3 |

### 1.4 Karatsuba multiplication
The same random error at three places, mean of five seeds.

| Injection point | RMSE |
|---|---:|
| Before the multiplier | 688.7 |
| Middle term | 17.9 |
| Output | 1.1 |

## 2. RTL simulation
`M=4, K=8, N=400`, six seeds, 9600 outputs per row. The inputs are random integers from −64 to 63. R is the re-seeding interval of FFIP; "–" means no re-seeding.

| Array | Site | L | R | RMSE | Mean error | Largest error | Outputs that differ |
|---|---|---:|---:|---:|---:|---:|---:|
| FIP | D | 2 | – | 145.5 | 9.4 | 688 | 97.9 % |
| FIP | D | 4 | – | 620.1 | 86.6 | 3,021 | 99.9 % |
| FIP | D | 6 | – | 2,687 | 123.2 | 13,394 | 100.0 % |
| FIP | D | 8 | – | 4,414 | -468.5 | 19,182 | 99.9 % |
| FIP | E | 2 | – | 1.8 | 1.0 | 4 | 71.1 % |
| FIP | E | 4 | – | 6.7 | 0.5 | 16 | 92.0 % |
| FIP | E | 6 | – | 26.3 | 2.6 | 64 | 98.2 % |
| FIP | E | 8 | – | 97.3 | -12.8 | 256 | 99.4 % |
| FIP | XI | 2 | – | 1.8 | -1.1 | 4 | 58.3 % |
| FIP | XI | 4 | – | 9.3 | -2.6 | 20 | 91.7 % |
| FIP | XI | 6 | – | 29.6 | -6.6 | 56 | 95.8 % |
| FIP | XI | 8 | – | 130.1 | -1.2 | 246 | 95.8 % |
| FFIP | D | 2 | – | 57,370 | 40,039 | 200,419 | 100.0 % |
| FFIP | D | 2 | 1 | 145.5 | 9.4 | 688 | 97.9 % |
| FFIP | D | 2 | 4 | 302.2 | 33.9 | 1,573 | 99.5 % |
| FFIP | D | 2 | 16 | 849.5 | 153.1 | 5,106 | 99.8 % |
| FFIP | D | 2 | 64 | 3,504 | 1,514 | 18,556 | 99.9 % |
| FFIP | D | 4 | – | 42,670 | 20,546 | 158,140 | 100.0 % |
| FFIP | D | 4 | 1 | 620.1 | 86.6 | 3,021 | 99.9 % |
| FFIP | D | 4 | 4 | 1,166 | 132.8 | 6,160 | 99.9 % |
| FFIP | D | 4 | 16 | 2,397 | 341.9 | 12,096 | 99.9 % |
| FFIP | D | 4 | 64 | 6,238 | 1,980 | 43,442 | 100.0 % |
| FFIP | D | 6 | – | 45,541 | 4,892 | 203,519 | 100.0 % |
| FFIP | D | 8 | – | 5,481 | -623.1 | 26,945 | 100.0 % |
| FFIP | E | 2 | – | 1.8 | 1.0 | 4 | 71.1 % |
| FFIP | E | 4 | – | 6.7 | 0.5 | 16 | 92.0 % |
| FFIP | E | 6 | – | 26.3 | 2.6 | 64 | 98.2 % |
| FFIP | E | 8 | – | 97.3 | -12.8 | 256 | 99.4 % |
| FFIP | XI | 2 | – | 1.8 | -1.1 | 4 | 58.3 % |
| FFIP | XI | 4 | – | 9.3 | -2.6 | 20 | 91.7 % |
| FFIP | XI | 6 | – | 29.6 | -6.6 | 56 | 95.8 % |
| FFIP | XI | 8 | – | 130.1 | -1.2 | 246 | 95.8 % |

## 3. Neural networks
Top-1 accuracy in percent on the 10,000 CIFAR-10 test images, unless another number is given. "Change" is in percentage points against the exact network, with a 95 % confidence interval for paired predictions. "p" is the McNemar test. The `.npz` file with the prediction for every image has the name in the last column.

### 3.1 ResNet-8
Exact FIP: 85.38 % (8538 of 10000 images). Original network in PyTorch: 85.38 %.

**FIP with approximate adders**

| Site | Adder | L | Top-1 | Change | 95 % interval | p | File |
|---|---|---:|---:|---:|---:|---:|---:|
| D | LOA | 1 | 83.03 | -2.35 | -2.84 to -1.86 | 8.8e-21 | `resnet8_D_loa_L1_R0_n10000` |
| D | LOA | 2 | 82.64 | -2.74 | -3.26 to -2.22 | 2.7e-25 | `resnet8_D_loa_L2_R0_n10000` |
| D | LOA | 3 | 81.05 | -4.33 | -4.91 to -3.75 | 1.9e-49 | `resnet8_D_loa_L3_R0_n10000` |
| D | LOA | 4 | 76.40 | -8.98 | -9.73 to -8.23 | 2.1e-124 | `resnet8_D_loa_L4_R0_n10000` |
| D | LOA | 8 | 11.29 | -74.09 | -75.02 to -73.16 | 0 | `resnet8_D_loa_L8_R0_n10000` |
| D | truncation | 1 | 54.49 | -30.89 | -31.95 to -29.83 | 0 | `resnet8_D_trunc_L1_R0_n10000` |
| D | truncation | 2 | 12.69 | -72.69 | -73.68 to -71.70 | 0 | `resnet8_D_trunc_L2_R0_n10000` |
| D | truncation | 4 | 9.86 | -75.52 | -76.41 to -74.63 | 0 | `resnet8_D_trunc_L4_R0_n10000` |
| D | pass one input | 1 | 63.85 | -21.53 | -22.45 to -20.61 | 0 | `resnet8_D_passb_L1_R0_n10000` |
| D | pass one input | 2 | 63.27 | -22.11 | -23.04 to -21.18 | 0 | `resnet8_D_passb_L2_R0_n10000` |
| D | pass one input | 4 | 31.96 | -53.42 | -54.49 to -52.35 | 0 | `resnet8_D_passb_L4_R0_n10000` |
| E | LOA | 2 | 85.33 | -0.05 | -0.16 to +0.06 | 0.49 | `resnet8_E_loa_L2_R0_n10000` |
| E | LOA | 4 | 85.34 | -0.04 | -0.16 to +0.08 | 0.64 | `resnet8_E_loa_L4_R0_n10000` |
| E | LOA | 8 | 85.38 | +0.00 | -0.18 to +0.18 | 1 | `resnet8_E_loa_L8_R0_n10000` |
| E | LOA | 10 | 84.74 | -0.64 | -0.99 to -0.29 | 0.00035 | `resnet8_E_loa_L10_R0_n10000` |
| E | LOA | 12 | 70.64 | -14.74 | -15.62 to -13.86 | 5e-231 | `resnet8_E_loa_L12_R0_n10000` |
| E | LOA | 14 | 12.83 | -72.55 | -73.51 to -71.59 | 0 | `resnet8_E_loa_L14_R0_n10000` |
| E | truncation | 4 | 85.33 | -0.05 | -0.19 to +0.09 | 0.58 | `resnet8_E_trunc_L4_R0_n10000` |
| E | truncation | 8 | 85.02 | -0.36 | -0.75 to +0.03 | 0.075 | `resnet8_E_trunc_L8_R0_n10000` |
| E | truncation | 10 | 68.23 | -17.15 | -18.04 to -16.26 | 1.6e-301 | `resnet8_E_trunc_L10_R0_n10000` |
| E | pass one input | 4 | 85.29 | -0.09 | -0.22 to +0.04 | 0.21 | `resnet8_E_passb_L4_R0_n10000` |
| E | pass one input | 8 | 85.39 | +0.01 | -0.19 to +0.21 | 1 | `resnet8_E_passb_L8_R0_n10000` |
| E | pass one input | 10 | 84.78 | -0.60 | -0.97 to -0.23 | 0.0015 | `resnet8_E_passb_L10_R0_n10000` |
| XI | LOA | 2 | 85.46 | +0.08 | -0.07 to +0.23 | 0.36 | `resnet8_XI_loa_L2_R0_n10000` |
| XI | LOA | 4 | 85.71 | +0.33 | +0.14 to +0.52 | 0.001 | `resnet8_XI_loa_L4_R0_n10000` |
| XI | LOA | 6 | 85.27 | -0.11 | -0.42 to +0.20 | 0.53 | `resnet8_XI_loa_L6_R0_n10000` |
| XI | LOA | 8 | 81.76 | -3.62 | -4.18 to -3.06 | 1.2e-37 | `resnet8_XI_loa_L8_R0_n10000` |
| XI | LOA | 10 | 29.80 | -55.58 | -56.61 to -54.55 | 0 | `resnet8_XI_loa_L10_R0_n10000` |

**FFIP with the LOA at D and re-seeding** (R = – means no re-seeding, 2000 images)

| L | R | Top-1 | Change | 95 % interval | p | File |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 4 | 29.47 | -55.91 | -56.94 to -54.88 | 0 | `resnet8_FFIP_loa_L1_R4_n10000` |
| 1 | 16 | 10.01 | -75.37 | -76.24 to -74.50 | 0 | `resnet8_FFIP_loa_L1_R16_n10000` |
| 1 | 64 | 9.99 | -75.39 | -76.26 to -74.52 | 0 | `resnet8_FFIP_loa_L1_R64_n10000` |
| 2 | 4 | 33.08 | -52.30 | -53.34 to -51.26 | 0 | `resnet8_FFIP_loa_L2_R4_n10000` |
| 2 | 16 | 10.00 | -75.38 | -76.25 to -74.51 | 0 | `resnet8_FFIP_loa_L2_R16_n10000` |
| 2 | 64 | 10.00 | -75.38 | -76.25 to -74.51 | 0 | `resnet8_FFIP_loa_L2_R64_n10000` |
| 2 | – | 9.95 | -74.80 | -76.77 to -72.83 | 0 | `resnet8_FFIP_loa_L2_R0_n2000` |

**MARLIN multipliers**

| Array | Level | Top-1 | Change | 95 % interval | p | File |
|---|---:|---:|---:|---:|---:|---:|
| MARLIN in the classical array | 8 | 85.44 | +0.06 | -0.09 to +0.21 | 0.53 | `resnet8_MC_marlin_L8_R0_n10000` |
| MARLIN in the classical array | 26 | 85.04 | -0.34 | -0.71 to +0.03 | 0.078 | `resnet8_MC_marlin_L26_R0_n10000` |
| MARLIN in the classical array | 32 | 82.27 | -3.11 | -3.70 to -2.52 | 2.9e-25 | `resnet8_MC_marlin_L32_R0_n10000` |
| MARLIN in the classical array | 47 | 81.95 | -3.43 | -4.03 to -2.83 | 7.9e-29 | `resnet8_MC_marlin_L47_R0_n10000` |
| MARLIN in FIP | 8 | 85.45 | +0.07 | -0.13 to +0.27 | 0.55 | `resnet8_MF_marlin_L8_R0_n10000` |
| MARLIN in FIP | 26 | 85.25 | -0.13 | -0.53 to +0.27 | 0.56 | `resnet8_MF_marlin_L26_R0_n10000` |
| MARLIN in FIP | 32 | 79.05 | -6.33 | -7.04 to -5.62 | 1.3e-69 | `resnet8_MF_marlin_L32_R0_n10000` |
| MARLIN in FIP | 47 | 78.34 | -7.04 | -7.77 to -6.31 | 7.3e-81 | `resnet8_MF_marlin_L47_R0_n10000` |

### 3.2 ResNet-20
Exact FIP: 91.60 % (9160 of 10000 images). Original network in PyTorch: 91.62 %. The original network runs in 64-bit floating point. In the integer network the steps between the matrix products use 32 bits.

**FIP with approximate adders**

| Site | Adder | L | Top-1 | Change | 95 % interval | p | File |
|---|---|---:|---:|---:|---:|---:|---:|
| D | LOA | 1 | 90.18 | -1.42 | -1.79 to -1.05 | 2.1e-14 | `resnet20_D_loa_L1_R0_n10000` |
| D | LOA | 2 | 90.05 | -1.55 | -1.92 to -1.18 | 2.2e-16 | `resnet20_D_loa_L2_R0_n10000` |
| D | LOA | 3 | 89.13 | -2.47 | -2.91 to -2.03 | 8.5e-29 | `resnet20_D_loa_L3_R0_n10000` |
| D | LOA | 4 | 87.30 | -4.30 | -4.84 to -3.76 | 9.7e-56 | `resnet20_D_loa_L4_R0_n10000` |
| D | LOA | 8 | 10.23 | -81.37 | -82.18 to -80.56 | 0 | `resnet20_D_loa_L8_R0_n10000` |
| D | truncation | 1 | 74.06 | -17.54 | -18.38 to -16.70 | 0 | `resnet20_D_trunc_L1_R0_n10000` |
| D | truncation | 2 | 16.68 | -74.92 | -75.83 to -74.01 | 0 | `resnet20_D_trunc_L2_R0_n10000` |
| D | truncation | 4 | 9.99 | -81.61 | -82.43 to -80.79 | 0 | `resnet20_D_trunc_L4_R0_n10000` |
| D | pass one input | 1 | 77.36 | -14.24 | -15.03 to -13.45 | 4.1e-279 | `resnet20_D_passb_L1_R0_n10000` |
| D | pass one input | 2 | 76.93 | -14.67 | -15.47 to -13.87 | 7.3e-288 | `resnet20_D_passb_L2_R0_n10000` |
| D | pass one input | 4 | 62.22 | -29.38 | -30.35 to -28.41 | 0 | `resnet20_D_passb_L4_R0_n10000` |
| E | LOA | 2 | 91.57 | -0.03 | -0.12 to +0.06 | 0.65 | `resnet20_E_loa_L2_R0_n10000` |
| E | LOA | 4 | 91.56 | -0.04 | -0.14 to +0.06 | 0.56 | `resnet20_E_loa_L4_R0_n10000` |
| E | LOA | 8 | 91.55 | -0.05 | -0.18 to +0.08 | 0.53 | `resnet20_E_loa_L8_R0_n10000` |
| E | LOA | 10 | 91.25 | -0.35 | -0.58 to -0.12 | 0.0043 | `resnet20_E_loa_L10_R0_n10000` |
| E | LOA | 12 | 85.76 | -5.84 | -6.43 to -5.25 | 1.2e-86 | `resnet20_E_loa_L12_R0_n10000` |
| E | LOA | 14 | 19.28 | -72.32 | -73.23 to -71.41 | 0 | `resnet20_E_loa_L14_R0_n10000` |
| E | truncation | 4 | 91.57 | -0.03 | -0.11 to +0.05 | 0.63 | `resnet20_E_trunc_L4_R0_n10000` |
| E | truncation | 8 | 91.36 | -0.24 | -0.49 to +0.01 | 0.072 | `resnet20_E_trunc_L8_R0_n10000` |
| E | truncation | 10 | 86.15 | -5.45 | -6.05 to -4.85 | 1.4e-72 | `resnet20_E_trunc_L10_R0_n10000` |
| E | pass one input | 4 | 91.58 | -0.02 | -0.12 to +0.08 | 0.84 | `resnet20_E_passb_L4_R0_n10000` |
| E | pass one input | 8 | 91.57 | -0.03 | -0.17 to +0.11 | 0.78 | `resnet20_E_passb_L8_R0_n10000` |
| E | pass one input | 10 | 91.13 | -0.47 | -0.71 to -0.23 | 0.00015 | `resnet20_E_passb_L10_R0_n10000` |
| XI | LOA | 2 | 91.53 | -0.07 | -0.19 to +0.05 | 0.34 | `resnet20_XI_loa_L2_R0_n10000` |
| XI | LOA | 4 | 91.59 | -0.01 | -0.18 to +0.16 | 1 | `resnet20_XI_loa_L4_R0_n10000` |
| XI | LOA | 6 | 91.48 | -0.12 | -0.33 to +0.09 | 0.29 | `resnet20_XI_loa_L6_R0_n10000` |
| XI | LOA | 8 | 90.24 | -1.36 | -1.73 to -0.99 | 4.4e-13 | `resnet20_XI_loa_L8_R0_n10000` |
| XI | LOA | 10 | 39.14 | -52.46 | -53.47 to -51.45 | 0 | `resnet20_XI_loa_L10_R0_n10000` |

**FFIP with the LOA at D and re-seeding** (R = – means no re-seeding, 2000 images)

| L | R | Top-1 | Change | 95 % interval | p | File |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 4 | 59.24 | -32.36 | -33.35 to -31.37 | 0 | `resnet20_FFIP_loa_L1_R4_n10000` |
| 1 | 16 | 10.00 | -81.60 | -82.43 to -80.77 | 0 | `resnet20_FFIP_loa_L1_R16_n10000` |
| 1 | 64 | 10.00 | -81.60 | -82.43 to -80.77 | 0 | `resnet20_FFIP_loa_L1_R64_n10000` |
| 2 | 4 | 62.41 | -29.19 | -30.16 to -28.22 | 0 | `resnet20_FFIP_loa_L2_R4_n10000` |
| 2 | 16 | 10.56 | -81.04 | -81.88 to -80.20 | 0 | `resnet20_FFIP_loa_L2_R16_n10000` |
| 2 | 64 | 10.00 | -81.60 | -82.43 to -80.77 | 0 | `resnet20_FFIP_loa_L2_R64_n10000` |
| 2 | – | 9.25 | -82.35 | -84.15 to -80.55 | 0 | `resnet20_FFIP_loa_L2_R0_n2000` |

**MARLIN multipliers**

| Array | Level | Top-1 | Change | 95 % interval | p | File |
|---|---:|---:|---:|---:|---:|---:|
| MARLIN in the classical array | 8 | 91.54 | -0.06 | -0.17 to +0.05 | 0.36 | `resnet20_MC_marlin_L8_R0_n10000` |
| MARLIN in the classical array | 26 | 91.13 | -0.47 | -0.74 to -0.20 | 0.00094 | `resnet20_MC_marlin_L26_R0_n10000` |
| MARLIN in the classical array | 32 | 88.98 | -2.62 | -3.09 to -2.15 | 6.5e-28 | `resnet20_MC_marlin_L32_R0_n10000` |
| MARLIN in the classical array | 47 | 88.63 | -2.97 | -3.45 to -2.49 | 8.1e-34 | `resnet20_MC_marlin_L47_R0_n10000` |
| MARLIN in FIP | 8 | 91.59 | -0.01 | -0.13 to +0.11 | 1 | `resnet20_MF_marlin_L8_R0_n10000` |
| MARLIN in FIP | 26 | 90.45 | -1.15 | -1.55 to -0.75 | 2.1e-08 | `resnet20_MF_marlin_L26_R0_n10000` |
| MARLIN in FIP | 32 | 47.90 | -43.70 | -44.74 to -42.66 | 0 | `resnet20_MF_marlin_L32_R0_n10000` |
| MARLIN in FIP | 47 | 44.27 | -47.33 | -48.37 to -46.29 | 0 | `resnet20_MF_marlin_L47_R0_n10000` |

### 3.3 One approximate layer at a time
ResNet-20, LOA with `L=8` at D in one layer, first 2000 images. The exact network reaches 91.60 % on these images.

| Layer | Top-1 | Change | 95 % interval | p | File |
|---:|---:|---:|---:|---:|---:|
| 1 | 9.20 | -82.40 | -84.23 to -80.57 | 0 | `resnet20_D_loa_L8_R0_n2000_layer0` |
| 2 | 79.40 | -12.20 | -13.87 to -10.53 | 3.3e-47 | `resnet20_D_loa_L8_R0_n2000_layer1` |
| 3 | 10.10 | -81.50 | -83.37 to -79.63 | 0 | `resnet20_D_loa_L8_R0_n2000_layer2` |
| 4 | 75.55 | -16.05 | -17.89 to -14.21 | 7e-65 | `resnet20_D_loa_L8_R0_n2000_layer3` |
| 5 | 19.15 | -72.45 | -74.55 to -70.35 | 0 | `resnet20_D_loa_L8_R0_n2000_layer4` |
| 6 | 38.10 | -53.50 | -55.86 to -51.14 | 2.2e-272 | `resnet20_D_loa_L8_R0_n2000_layer5` |
| 7 | 71.15 | -20.45 | -22.46 to -18.44 | 9.8e-85 | `resnet20_D_loa_L8_R0_n2000_layer6` |
| 8 | 42.05 | -49.55 | -51.85 to -47.25 | 1.1e-263 | `resnet20_D_loa_L8_R0_n2000_layer7` |
| 9 | 46.10 | -45.50 | -47.85 to -43.15 | 1.1e-227 | `resnet20_D_loa_L8_R0_n2000_layer8` |
| 10 | 83.40 | -8.20 | -9.60 to -6.80 | 1.3e-31 | `resnet20_D_loa_L8_R0_n2000_layer9` |
| 11 | 85.70 | -5.90 | -7.26 to -4.54 | 1.3e-17 | `resnet20_D_loa_L8_R0_n2000_layer10` |
| 12 | 59.20 | -32.40 | -34.57 to -30.23 | 5.8e-164 | `resnet20_D_loa_L8_R0_n2000_layer11` |
| 13 | 81.85 | -9.75 | -11.34 to -8.16 | 6.9e-34 | `resnet20_D_loa_L8_R0_n2000_layer12` |
| 14 | 63.75 | -27.85 | -29.98 to -25.72 | 5.2e-131 | `resnet20_D_loa_L8_R0_n2000_layer13` |
| 15 | 54.25 | -37.35 | -39.64 to -35.06 | 5.5e-181 | `resnet20_D_loa_L8_R0_n2000_layer14` |
| 16 | 59.50 | -32.10 | -34.33 to -29.87 | 4e-151 | `resnet20_D_loa_L8_R0_n2000_layer15` |
| 17 | 67.40 | -24.20 | -26.27 to -22.13 | 1.2e-108 | `resnet20_D_loa_L8_R0_n2000_layer16` |
| 18 | 41.10 | -50.50 | -52.88 to -48.12 | 5.9e-252 | `resnet20_D_loa_L8_R0_n2000_layer17` |
| 19 | 74.35 | -17.25 | -19.08 to -15.42 | 2e-76 | `resnet20_D_loa_L8_R0_n2000_layer18` |
| 20 | 66.60 | -25.00 | -27.07 to -22.93 | 2.2e-115 | `resnet20_D_loa_L8_R0_n2000_layer19` |

## 4. Synthesis and power
Cadence Genus, 28-nm FD-SOI, 0.85 V, 25 °C, high effort. All designs in this section meet their clock. "Total area" is cell area plus estimated wiring area.

### 4.1 All 16×16 designs at 4 ns
Power in mW from three activity sources. "With delays" is the value used in the paper. Changes are against the classical array.

| Design | Cells | Cell area (µm²) | Wiring area (µm²) | Total area (µm²) | Area change | Default activity | No delays | With delays | Power change |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Classical, exact | 47,268 | 52,710 | 20,280 | 72,991 | +0.0 % | 14.68 | 15.05 | 29.62 | +0.0 % |
| **FIP, exact** | 40,495 | 45,174 | 17,450 | 62,624 | -14.2 % | 14.50 | 11.91 | 20.85 | -29.6 % |
| FIP, D, L=2 | 38,665 | 45,384 | 16,632 | 62,016 | -15.0 % | 14.24 | 11.77 | 19.46 | -34.3 % |
| FIP, E, L=8 | 40,642 | 45,130 | 17,507 | 62,637 | -14.2 % | 14.64 | 11.78 | 20.61 | -30.4 % |
| FIP, E, L=10 | – | – | – | 62,493 | -14.4 % | 14.57 | 11.71 | 20.50 | -30.8 % |
| FIP, XI, L=8 | 40,385 | 45,151 | 17,409 | 62,560 | -14.3 % | 14.42 | 11.91 | 20.79 | -29.8 % |
| **FFIP, exact** | 49,368 | 57,081 | 20,714 | 77,795 | +6.6 % | 14.72 | 16.53 | 22.67 | -23.5 % |
| FFIP, D, L=2 | 49,472 | 56,344 | 20,716 | 77,060 | +5.6 % | 14.73 | 14.18 | 20.85 | -29.6 % |
| FFIP, E, L=8 | 49,294 | 56,949 | 20,718 | 77,666 | +6.4 % | 14.71 | 16.35 | 22.52 | -24.0 % |
| FFIP, XI, L=8 | 49,217 | 57,060 | 20,661 | 77,721 | +6.5 % | 14.63 | 16.52 | 22.67 | -23.5 % |
| Classical, MARLIN 8 | 55,606 | 65,702 | 23,470 | 89,172 | +22.2 % | 12.80 | 14.74 | 23.96 | -19.1 % |
| Classical, MARLIN 26 | 53,605 | 60,517 | 22,360 | 82,877 | +13.5 % | 11.99 | 13.52 | 23.16 | -21.8 % |
| Classical, MARLIN 32 | 54,543 | 64,953 | 23,066 | 88,019 | +20.6 % | 12.58 | 14.55 | 23.59 | -20.4 % |
| Classical, MARLIN 47 | 50,082 | 57,078 | 20,992 | 78,071 | +7.0 % | 11.49 | 12.41 | 21.66 | -26.9 % |
| FIP, MARLIN 8 | 39,423 | 46,408 | 17,067 | 63,475 | -13.0 % | 14.38 | 11.39 | 22.01 | -25.7 % |
| FIP, MARLIN 26 | 37,893 | 44,506 | 16,373 | 60,879 | -16.6 % | 13.77 | 10.88 | 20.71 | -30.1 % |
| FIP, MARLIN 32 | 39,090 | 46,127 | 16,932 | 63,059 | -13.6 % | 14.39 | 11.30 | 21.78 | -26.5 % |
| FIP, MARLIN 47 | 36,008 | 42,610 | 15,657 | 58,267 | -20.2 % | 13.29 | 10.23 | 19.74 | -33.4 % |

### 4.2 Area by type of cell

| Exact array | Arithmetic (µm²) | Registers (µm²) | Other cells (µm²) | Wiring (µm²) | Total (µm²) | Flip-flops |
|---|---:|---:|---:|---:|---:|---:|
| Classical | 31,234 | 8,308 | 13,168 | 20,280 | 72,991 | 3,428 |
| FIP | 29,185 | 6,795 | 9,193 | 17,450 | 62,624 | 2,839 |
| FFIP | 29,258 | 12,653 | 15,170 | 20,714 | 77,795 | 5,286 |

### 4.3 Clock period
Total area in µm² of the exact 16×16 arrays.

| Period (ns) | Clock (MHz) | Classical | FIP | FFIP | FIP change | FFIP change |
|---:|---:|---:|---:|---:|---:|---:|
| 1.6 | 625 | 85,132 | 102,568 | 86,611 | +20.5 % | +1.7 % |
| 2.0 | 500 | 79,875 | 75,896 | 80,678 | -5.0 % | +1.0 % |
| 2.5 | 400 | 77,069 | 73,793 | 79,877 | -4.3 % | +3.6 % |
| 3.0 | 333 | 74,656 | 65,558 | 78,477 | -12.2 % | +5.1 % |
| 4.0 | 250 | 72,991 | 62,624 | 77,795 | -14.2 % | +6.6 % |
| 5.0 | 200 | 70,538 | 62,312 | 76,665 | -11.7 % | +8.7 % |

### 4.4 Array size
Total area in µm² at 4 ns.

| M×K | Classical | FIP | FFIP | FIP change | FFIP change |
|---|---:|---:|---:|---:|---:|
| 3×8 | 7,064 | 8,073 | 9,646 | +14.3 % | +36.6 % |
| 8×16 | 37,485 | 33,932 | 42,060 | -9.5 % | +12.2 % |
| 16×16 | 72,991 | 62,624 | 77,795 | -14.2 % | +6.6 % |

### 4.5 Shared alpha unit
FFIP, 3×8, 3 ns, earlier version of the arrays.

| Alpha hardware | Total area (µm²) | Change |
|---|---:|---:|
| One unit per row | 10,834 |  |
| One shared unit | 9,269 | -14.4 % |

## 5. Place and route
Cadence Innovus, exact 16×16 arrays, 4 ns. Power is from simulation with the extracted wire delays.

| Array | Cell area (µm²) | Change | Wire length (mm) | Change | Power (mW) | Change |
|---|---:|---:|---:|---:|---:|---:|
| Classical | 52,837 | +0.0 % | 630 | +0.0 % | 31.15 | +0.0 % |
| FIP | 45,252 | -14.4 % | 583 | -7.4 % | 20.62 | -33.8 % |
| FFIP | 57,212 | +8.3 % | 735 | +16.7 % | 20.79 | -33.3 % |
