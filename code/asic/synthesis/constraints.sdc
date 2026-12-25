# Timing constraints for baseline FFIP systolic_array synthesis (Genus, 28nm FD-SOI).
# Starting-point constraints for the first PPA de-risk run — clock period is a
# placeholder to be tightened toward Fmax once the first report lands.
#
# Top: systolic_array (MODE=1 FFIP; also run MODE=0 FIP and a BASELINE variant).

# 500 MHz starting target (2.0 ns). Genus will report slack; tighten from there.
create_clock -name clk -period 2.0 [get_ports clk]

# Modest I/O timing budget (20% of period) so paths are constrained but not dominated by I/O.
set_input_delay  0.4 -clock clk [remove_from_collection [all_inputs]  [get_ports clk]]
set_output_delay 0.4 -clock clk [all_outputs]

# Clock uncertainty for setup margin (skew + jitter placeholder).
set_clock_uncertainty 0.1 [get_clocks clk]

# Reset is not timing-critical.
set_false_path -from [get_ports resetn]
