# Code

| Folder | Content | Needs |
|---|---|---|
| [rtl](rtl) | SystemVerilog arrays and adders | – |
| [rtl/cocotb_sim](rtl/cocotb_sim) | Simulation tests | Icarus Verilog, cocotb |
| [golden_model](golden_model) | Python reference, error models, network tests | NumPy; PyTorch for the networks |
| [asic](asic) | Synthesis, netlist simulation, power, place and route | Cadence tools and a 28-nm kit |

Names used in comments: "C1" is the placement analysis, "point A" the classical array, "point B" the classical array with MARLIN multipliers. A file name that ends in `_ff` is a free-running array, which accepts one column per cycle.
