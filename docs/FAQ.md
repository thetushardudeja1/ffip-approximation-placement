# Questions and answers

## Terms

| Term | Meaning |
|---|---|
| `M`, `K`, `N` | Rows of the array, length of one inner product, number of columns |
| `L` | Number of approximate low bits in an adder. 0 is exact |
| `R` | Re-seeding interval of FFIP: a fresh sum is loaded every `R` columns |
| Site D, E, XI | Before the multiplier, after the multiplier, inside the alpha unit |
| Alpha, beta | The two corrections of FIP: `a0·a1 + a2·a3 + …` and `b0·b1 + b2·b3 + …` |
| LOA | Lower-part OR adder |
| MARLIN | A published approximate multiplier with 256 levels |
| RMSE | Square root of the mean squared error |
| Points | Difference of two percentages. From 91.60 % to 90.05 % is 1.55 points |
| TPE | Transfer, Persistence, Exposure: how much an error is enlarged, how long it stays, and how much hardware is at that place |

## The idea

**Is FIP approximate?** No. Exact FIP gives the same integer result as the classical product. Errors appear only when an adder or a multiplier is replaced by an approximate one.

**Is FIP new?** No. Winograd published it in 1968, and FFIP was published in 2024 with FPGA results. This work adds the error analysis for each adder position, arrays with shared correction units in standard cells, and the re-seeding rule.

**Why is an error before the multiplier worse?** It is multiplied by the other sum. See the example in [ERROR_INJECTION.md](ERROR_INJECTION.md#example).

## The hardware

**FIP needs half the main multipliers. Why is the area only 14.2 % smaller?** The multipliers are 9 bits wide, not 8, and FIP needs correction hardware. The synthesis tool also merges the multipliers and adders of the classical array well. The arithmetic area falls by 6.6 %; the rest of the saving is in registers, other cells and wiring.

**Why is the power saving larger than the area saving?** The classical array has twice as many products in a longer chain, so it has more glitches. This is visible only in a simulation with delays.

**Why is FFIP larger than the classical array?** It keeps every sum in a register, which needs 2447 more flip-flops than FIP. On an FPGA registers are available beside the multipliers. In standard cells each one costs area.

**When is FFIP better than FIP?** At high clock rates. In FIP the first adder and the multiplier are in the same cycle. At 625 MHz FIP is 20.5 % larger than the classical array, and FFIP is 1.7 % larger.

**What is the smallest useful size?** At 3×8 FIP is 14.3 % larger than the classical array, at 8×16 it is 9.5 % smaller. Sizes between them were not tested.

## The approximation

**How many bits can be approximate?** At E, 8 bits without a measurable loss and 10 bits with a loss of 0.64 and 0.35 points. At XI, 6 bits. At D, none if the loss must stay below one point.

**Why does E save so little power?** A 16×16 array has 32 adders at E, 256 at D and 128 main multipliers.

**Does the type of adder matter?** Two other simple adders were tested. At E all three are safe with 8 bits. At D all three lose more than one point with a single bit.

**Can re-seeding make approximation at D usable in FFIP?** It reduces the RTL error strongly, but not enough for the networks. With a fresh sum in every column FFIP is as accurate as FIP, which still loses more than one point.

**ResNet-8 with XI and `L = 4` is 0.33 points better than the exact network. Why?** The McNemar test gives p = 0.001, so chance alone is an unlikely explanation for this one setting. About 100 settings were tested, though, and ResNet-20 does not show the effect. We draw no conclusion from it.

**Why does MARLIN level 47 fail in FIP but not in the classical array?** The error of MARLIN depends on its inputs. In FIP the inputs are sums, and their distribution differs from that of the original numbers. ResNet-20 falls to 44.27 % in FIP and stays at 88.63 % in the classical array.

## The method

**Why does the repository say 29.6 % when an earlier version said 18.8 %?** The earlier value used the switching activity of the RTL simulation, which has no gate delays. The new value uses the synthesized netlist with delays. The area result did not change.

**Why does the file `matrix_ff_16x16.csv` contain other power values?** They are from the earlier RTL activity. The final values are in `gate_level_power.csv`.

**Was beta approximated?** No. It stayed exact in all tests.

**Can I run the ASIC part?** Only with your own 28-nm kit and Cadence licences. The logged results are in `results/synth`.
