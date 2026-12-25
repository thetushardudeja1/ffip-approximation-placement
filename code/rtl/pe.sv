// Universal PE (processing element) MAC core, shared across BASELINE, FIP,
// and FFIP modes. This is deliberately mode-agnostic: by the time operands
// reach this module, all pre-adder work (fresh pairwise cross-sums for FIP,
// or the running-recurrence combine for FFIP -- see preadder.sv) has already
// happened upstream. This PE always just computes
//
//     resulta = x0*y0 + x1*y1 + chainin
//
// registered once per cycle. BASELINE ties the second pair to zero (PAIRS=1
// effectively), so it degenerates to a plain single multiply-accumulate;
// FIP/FFIP drive both pairs, giving one multiply-add per two collapsed
// K-indices instead of one multiply per K-index -- the literal "half the
// multipliers" FFIP claim, realized here as two 9-bit signed multiplies
// summed per PE per cycle instead of two separate PEs.
//
// Operand width defaults to 9 bits (X_WIDTH/Y_WIDTH), matching the
// pre-adder-widened operand width used throughout this project (one bit
// wider than the raw 8-bit activation/weight width, to hold a+b without
// overflow) -- this is also why MARLIN's 9x9 approximate multiplier is a
// directly reusable drop-in for design point B/E in the fairness matrix.
// APPROX_BITS approximates the two ACCUMULATION adds (not the multipliers) with
// approx_adder/LOA. Default 0 = exact, so the main MAC datapath is untouched.
// It exists so that correction_term_unit -- which computes alpha/xi and is built
// from these PEs -- can be approximated as C1's "xi" site. Only the adds are
// approximated, keeping the operator identical to sites D and E so that
// PLACEMENT remains the sole difference between design points.
module pe #(
    parameter int X_WIDTH = 9,
    parameter int Y_WIDTH = 9,
    parameter int CHAIN_WIDTH = 23,
    parameter int APPROX_BITS = 0,
    // FIX C: approximate the MULTIPLIER inside the restructured PE.
    //   MULT_KIND = 0 -> behavioral exact (the verified baseline)
    //   MULT_KIND = 1 -> MARLIN's 9x9 signed Baugh-Wooley/Dadda multiplier
    // This is the combination nobody appears to have tried: algebraic
    // multiplier-COUNT reduction (FIP halves them) composed with approximate
    // multipliers on the ones that remain. It also puts approximation where the
    // hardware actually IS -- the fairness matrix showed the safe correction
    // sites are O(K) shared and amortize away at scale, buying ~1%, while the
    // multipliers are O(M*K).
    // The fit is exact: FIP's pre-adder already widens operands to 9 bits, which
    // is precisely MARLIN's native width, so unlike the classic baseline there is
    // no sign-extension step and no wasted multiplier width.
    parameter int MULT_KIND = 0,
    parameter int MARLIN_LEVEL = 0
) (
    input  logic clk,
    input  logic resetn,       // active-low synchronous reset
    input  logic en,

    input  logic signed [X_WIDTH-1:0] x0, x1,
    input  logic signed [Y_WIDTH-1:0] y0, y1,
    input  logic signed [CHAIN_WIDTH-1:0] chainin,

    output logic signed [CHAIN_WIDTH-1:0] resulta,
    output logic signed [CHAIN_WIDTH-1:0] chainout
);

    logic signed [CHAIN_WIDTH-1:0] prod0, prod1, sum;

    generate
        if (MULT_KIND == 0) begin : g_exact_mult
            assign prod0 = CHAIN_WIDTH'(x0) * CHAIN_WIDTH'(y0);
            assign prod1 = CHAIN_WIDTH'(x1) * CHAIN_WIDTH'(y1);
        end else begin : g_marlin_mult
            logic signed [2*X_WIDTH-1:0] m0, m1;
            mult_unit #(.WIDTH(X_WIDTH), .KIND(1),
                        .MARLIN_LEVEL(MARLIN_LEVEL)) u_m0 (
                .a(x0), .b(y0), .p(m0));
            mult_unit #(.WIDTH(X_WIDTH), .KIND(1),
                        .MARLIN_LEVEL(MARLIN_LEVEL)) u_m1 (
                .a(x1), .b(y1), .p(m1));
            assign prod0 = CHAIN_WIDTH'(m0);
            assign prod1 = CHAIN_WIDTH'(m1);
        end
    endgenerate

    generate
        if (APPROX_BITS <= 0) begin : g_exact_acc
            assign sum = prod0 + prod1 + chainin;
        end else begin : g_approx_acc
            // Two staged approximate adds. Multipliers stay EXACT -- this site
            // is about the accumulation, so that the only operator in play
            // across all fairness-matrix points is the same LOA adder.
            logic signed [CHAIN_WIDTH:0] t1, t2;
            approx_adder #(.WIDTH(CHAIN_WIDTH), .APPROX_BITS(APPROX_BITS)) u_acc0 (
                .a(prod0), .b(prod1), .sum(t1));
            approx_adder #(.WIDTH(CHAIN_WIDTH), .APPROX_BITS(APPROX_BITS)) u_acc1 (
                .a(t1[CHAIN_WIDTH-1:0]), .b(chainin), .sum(t2));
            assign sum = t2[CHAIN_WIDTH-1:0];
        end
    endgenerate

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
