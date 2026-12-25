// CLASSIC (non-restructured) MAC processing element:
//     resulta = a0*b0 + a1*b1 + chainin      (registered)
//
// This is NOT pe.sv. pe.sv sits downstream of preadder.sv and multiplies
// PRE-SUMMED operands, so each of its multiplies covers TWO k-indices -- that
// collapsing is exactly FFIP/FIP's "half the multipliers" trick. This module
// multiplies RAW activation/weight pairs, so each multiply covers ONE k-index.
// That is the whole point: it is the honest reference the restructured algebra
// must beat, and it needs 2x the multipliers for the same K.
//
// Operand width is A_WIDTH (8) not X_WIDTH (9): with no pre-adder there is no
// operand widening, so the classic baseline legitimately gets 8x8 multipliers
// while FIP/FFIP need 9x9. Reporting that difference honestly is a stated
// requirement of the plan, and it cuts AGAINST the restructured design.
module baseline_pe #(
    parameter int A_WIDTH = 8,
    parameter int CHAIN_WIDTH = 23,
    parameter int MULT_KIND = 0,                 // 0 = exact, 1 = MARLIN (needs A_WIDTH 9)
    parameter int MARLIN_LEVEL = 0,              // MARLIN's own level numbering; 0 = exact
    parameter logic [13:0] RES_MASK  = 14'h3FFF
) (
    input  logic clk,
    input  logic resetn,
    input  logic en,

    input  logic signed [A_WIDTH-1:0] a0, b0,
    input  logic signed [A_WIDTH-1:0] a1, b1,
    input  logic signed [CHAIN_WIDTH-1:0] chainin,

    output logic signed [CHAIN_WIDTH-1:0] resulta,
    output logic signed [CHAIN_WIDTH-1:0] chainout
);

    // ⚠️ MARLIN is hard-wired 9x9, but the classic baseline's operands are
    // A_WIDTH (8) bits. Connecting an 8-bit signed operand straight to MARLIN's
    // `input logic [8:0]` port would ZERO-extend it (the port is declared
    // unsigned), turning every negative activation into a large positive one --
    // a silent, catastrophic miscompare that only shows up as "point B is
    // wildly inaccurate", which is easy to mistake for approximation error.
    // So widen explicitly, with SIGN extension. This also matches what the
    // accuracy model does: marlin_lut.py indexes the 9-bit LUT as
    // lut[v & 0x1FF, ...], i.e. the two's-complement 9-bit image of the same
    // 8-bit value -- so RTL and golden model see identical operands.
    localparam int MW = (MULT_KIND == 1) ? 9 : A_WIDTH;

    logic signed [MW-1:0] a0_w, b0_w, a1_w, b1_w;
    assign a0_w = MW'(a0);   // signed operands -> sign-extending cast
    assign b0_w = MW'(b0);
    assign a1_w = MW'(a1);
    assign b1_w = MW'(b1);

    logic signed [2*MW-1:0] p0, p1;

    mult_unit #(.WIDTH(MW), .KIND(MULT_KIND),
                .MARLIN_LEVEL(MARLIN_LEVEL), .RES_MASK(RES_MASK)) u_m0 (
        .a(a0_w), .b(b0_w), .p(p0));
    mult_unit #(.WIDTH(MW), .KIND(MULT_KIND),
                .MARLIN_LEVEL(MARLIN_LEVEL), .RES_MASK(RES_MASK)) u_m1 (
        .a(a1_w), .b(b1_w), .p(p1));

    logic signed [CHAIN_WIDTH-1:0] sum;
    assign sum = CHAIN_WIDTH'(p0) + CHAIN_WIDTH'(p1) + chainin;

    always_ff @(posedge clk) begin
        if (!resetn) begin
            resulta  <= '0;
            chainout <= '0;
        end else if (en) begin
            resulta  <= sum;
            chainout <= sum;
        end
    end

endmodule
