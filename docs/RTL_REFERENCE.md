# RTL reference

SystemVerilog modules in `code/rtl`. All registers use the rising clock edge and a synchronous, active-low reset (`resetn`).

> **Names.** The paper calls the stationary matrix `A` and the streamed matrix `B`. Some comments in the code call them activations and weights. In the network tests it is the other way round: the weights are stationary. The arithmetic is the same.

## Module hierarchy

```
systolic_array_ff            FIP (MODE=0) or FFIP (MODE=1)
├── correction_term_unit     beta, one unit for all rows
│   └── pe  × K/4
├── correction_term_unit     alpha, one unit for all rows   ← site XI
│   └── pe  × K/4
└── row × M
    ├── preadder × K/2       ← site D
    │   └── approx_adder × 2
    ├── pe × K/4             two multipliers each
    │   └── mult_unit × 2
    └── correction_unit      ← site E
        └── approx_adder × 2

baseline_array_ff            classical array
└── row × M
    └── baseline_pe × K/2    two multipliers each
```

## `systolic_array_ff`

### Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `MODE` | 1 | 0 = FIP, 1 = FFIP |
| `M` | 3 | Rows |
| `K` | 8 | Length of one inner product, a multiple of 4 |
| `A_WIDTH` | 8 | Input width |
| `X_WIDTH` | 9 | Width of the sums before the multiplier |
| `CHAIN_WIDTH` | 23 | Width of the partial sum in a row |
| `OUT_WIDTH` | 28 | Output width |
| `PREADD_APPROX_BITS` | 0 | Approximate bits at site D |
| `CORR_APPROX_BITS` | 0 | Approximate bits at site E |
| `XI_APPROX_BITS` | 0 | Approximate bits at site XI |
| `MULT_KIND`, `MARLIN_LEVEL` | 0, 0 | 1 = MARLIN multiplier with the given level |
| `RECUR_TRUNC` | 0 | Removes low bits of the FFIP registers; not used in the paper |
| `PREADD_BYPASS` | 0 | For an area estimate only. The arithmetic is then wrong |

### Ports

| Port | Direction | Meaning |
|---|---|---|
| `clk`, `resetn` | in | Clock and reset |
| `en` | in | 1 = the pipeline moves, 0 = it holds |
| `a_rows[M][K]` | in | Stationary matrix, constant during a run |
| `b_row[K]` | in | One column of `B` per cycle |
| `y_row[K]` | in | FFIP only: column difference `b[n] − b[n−1]`, or `b[n]` when `col0` is 1 |
| `col0` | in | FFIP only: 1 = load a fresh sum |
| `alpha_row`, `alpha_calc_en`, `alpha_calc_load` | in | Control of the shared alpha unit |
| `c_out[M]` | out | One output column |
| `c_valid` | out | 1 when `c_out` is valid |

### How to run it

1. **Reset**, then set `a_rows`.
2. **Prepare alpha** with `en = 0`. For each row: set `alpha_row`, hold `alpha_calc_en = 1` for `K/4` cycles, then `alpha_calc_load = 1` for one cycle. This takes `M·(K/4 + 1)` cycles, or 80 cycles at 16×16.
3. **Stream** with `en = 1`. Give one column in each cycle. For FFIP, `col0 = 1` in the first column.
4. **Read** `c_out` while `c_valid = 1`. One column leaves in every cycle.

```
cycle      0    1    2    3    4    5    6    7
b_row      b0   b1   b2   b3   b4   b5   b6   b7
c_out                                    c0   c1      FIP, K = 16 (latency 6)
```

The delay of the inputs from one PE to the next is made inside the array. The user gives a full column at once.

### Re-seeding FFIP

Set `col0 = 1` and `y_row = b[n]` in every `R`-th column. The register then loads `a + b[n]` in place of the updated value, and the error collected so far is removed. No extra hardware is needed in the data path.

### Latency and size

| | Classical | FIP | FFIP |
|---|---|---|---|
| PEs per row | K/2 | K/4 | K/4 |
| Latency in cycles | K/2 + 1 | K/4 + 2 | K/4 + 3 |
| Latency at K = 16 | 9 | 6 | 7 |
| Main multipliers | M·K | M·K/2 | M·K/2 |
| Correction multipliers | 0 | K | K |
| Registers for the sums | 0 | 0 | 9·M·K bits |

At 16×16 the last row is 2304 bits. The synthesized FFIP array has 2447 more flip-flops than FIP; the others align beta and count the pipeline fill.

FFIP is one cycle longer than FIP because its sum is registered. Beta is therefore delayed by one cycle in FFIP (`BETA_DELAY`).

## `approx_adder`

Lower-part OR adder with `APPROX_BITS = L`.

| Part | Logic |
|---|---|
| Low `L` bits | bitwise OR of `a` and `b` |
| Carry into the upper part | `a[L−1] & b[L−1]` |
| Upper bits | exact signed addition |

`L = 0` gives an exact adder. `L` is limited to `WIDTH − 1`, so the sign bit is always exact. At the 9-bit site D the largest value is 8.

Example with `L = 2`: `6 + 3 = 0110 + 0011`. The low bits give `10 | 11 = 11`, the carry is `1 & 1 = 1`, and the upper part is `01 + 00 + 1 = 10`. The result is `1011 = 11`, not 9.

## Other modules

| Module | Function | Registered |
|---|---|---|
| `preadder` | FIP: `p = a0 + b1`, `q = a1 + b0`. FFIP: `p ← p + y` | FFIP only |
| `pe` | `chainout ← x0·y0 + x1·y1 + chainin` | yes |
| `correction_term_unit` | Sum of `v[0]·v[1] + v[2]·v[3] + …` for alpha or beta | yes |
| `correction_unit` | `c ← chain − alpha − beta`, as two additions of negated values | yes |
| `mult_unit` | Exact multiplier or MARLIN | no |
| `baseline_pe` | `chainout ← a0·b0 + a1·b1 + chainin` | yes |

`systolic_array`, `baseline_array`, `mac_lane` and `accumulator` belong to the earlier version, which does not accept a column in every cycle. Do not compare the areas of the earlier arrays with each other: they do not have the same throughput.

## MARLIN multipliers

`mult_unit` with `KIND = 1` needs `HA.sv`, `FA.sv` and `mul_9x9_signed_bw.sv` from the MARLIN repository. The operands must be 9 bits wide. The level uses the numbering of MARLIN (0 = exact, 255 = strongest approximation) and is inverted inside the module to form the mask of the multiplier. Icarus Verilog cannot read the MARLIN files, so these designs were simulated in Xcelium.
