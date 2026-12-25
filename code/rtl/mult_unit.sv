// Multiplier abstraction so the SAME array RTL can be built with either an exact
// multiplier or the published SOTA approximate multiplier, with nothing else
// changing. This is what makes fairness-matrix point B meaningful.
//
//   KIND = 0 : behavioral exact signed multiply (points A / C / D / E)
//   KIND = 1 : MARLIN reconfigurable approximate multiplier
//              (Guella et al., IEEE TCAS-I 2024) -- point B, "the real competitor"
//
// MARLIN interface notes (from code/MARLIN-main/approximate_multiplier/rtl/
// mul_9x9_signed_bw.sv, read directly rather than assumed):
//   * fixed 9x9 signed, Baugh-Wooley + Dadda tree, fully combinational
//   * `appr_mask` (8 bit) gates partial products: a mask bit of 1 passes the PP
//     through, 0 forces it. So ALL-ONES (8'hFF) is the EXACT configuration and
//     clearing low bits increases approximation.
//   * `res_mask` (14 bit) selects output precision; all-ones = full precision.
// Both are ports, not parameters, so they are driven from module parameters here
// -- which also leaves the door open to a runtime CSR later (the plan asks for a
// runtime `approx_level`; this is still compile-time and that gap is deliberate).
//
// 🔑 LEVEL vs MASK -- the one detail that would silently invalidate point B.
// MARLIN's published artifacts are indexed by an approximation LEVEL (their
// error tables, per-level power reports, and the bw_mult_9_9_<level>.h LUTs our
// golden model reads). The level is NOT the mask: their own characterization
// testbench drives
//       appr_mask_i = ~appr;
// (tb/tb_all_comb.sv, the loop that writes results_9x9_approx.txt from which
// LUT_convert.py generates the headers). So level 0 -> mask 8'hFF = exact, and
// level 255 -> mask 8'h00 = maximum approximation. This module therefore takes
// the LEVEL and complements it internally, so RTL and golden model cannot drift
// apart: getting this backwards would pair point B's synthesized hardware with
// a completely different point's accuracy number and the mistake would not show
// up as an error anywhere.
//
// RES_MASK likewise is not a free choice. Their TB sets
//       res_mask_i[EFF_MAC_OUT_WIDTH-1-4 : 0] = '1;
// with the zeroing clause only firing when EFF_MAC_OUT_WIDTH < MAC_OUT_WIDTH.
// At a full 9x9 (EFF_MAC_OUT_WIDTH = 18 = MAC_OUT_WIDTH) that clause is dead
// and res_mask is all ones, so 14'h3FFF is the value the LUTs were generated
// under. Changing it would invalidate the LUT-based accuracy model.
//
// ⚠️ LOCAL SIMULATION LIMIT: Icarus cannot parse MARLIN's unpacked-array
// parameters (`parameter int n_rows [N_LEVELS-1:0] = {...}`) and dies with a
// syntax error at that line. Their file is deliberately left UNMODIFIED so the
// paper can claim their published operator was used as-is; KIND=1 is therefore
// verified and synthesized on the server (Xcelium / Genus), while local cocotb
// runs use KIND=0. Accuracy modelling for MARLIN uses their exact per-input-pair
// LUTs via code/golden_model/marlin_lut.py, which is stronger evidence than
// RTL simulation anyway.
module mult_unit #(
    parameter int WIDTH = 9,              // must be 9 when KIND = 1
    parameter int KIND = 0,
    // MARLIN approximation LEVEL in their own numbering (0 = exact, 255 = max),
    // matching bw_mult_9_9_<level>.h. Converted to appr_mask below -- see header.
    parameter int MARLIN_LEVEL = 0,
    parameter logic [13:0] RES_MASK = 14'h3FFF   // all ones = full precision
) (
    input  logic signed [WIDTH-1:0] a,
    input  logic signed [WIDTH-1:0] b,
    output logic signed [2*WIDTH-1:0] p
);

    // The level -> mask complement, in exactly one place.
    localparam logic [7:0] APPR_MASK = ~MARLIN_LEVEL[7:0];

    generate
        if (KIND == 0) begin : g_exact
            assign p = $signed(a) * $signed(b);
        end else begin : g_marlin
            // MARLIN is hard-coded 9x9 (its Dadda-tree shape parameters assume
            // it), so WIDTH must be 9 here.
            logic [2*WIDTH-1:0] res;
            mul_9x9_signed_bw u_marlin (
                .a         (a),
                .b         (b),
                .res_mask  (RES_MASK),
                .appr_mask (APPR_MASK),
                .res       (res)
            );
            assign p = $signed(res);
        end
    endgenerate

endmodule
