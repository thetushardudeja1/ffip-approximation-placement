// Applies the FIP/FFIP correction terms to a PE chain's raw output:
//     c_corrected[m,n] = chain_result[m,n] - alpha[m] - beta[n]
// matching the final "c = c - alpha[:,None] - beta[None,:]" step in
// code/golden_model/ffip.py's fip_matmul/ffip_matmul.
//
// alpha (row-side, from activations) is the runtime-computed term -- this is
// the "xi" path in code/golden_model/error_injection.py, the realistic
// runtime approximation target. beta (column-side, from stationary weights)
// is precomputable offline and exact for free in a weight-stationary array;
// it is passed in here as a plain input rather than computed, since nothing
// upstream of this module should ever need to approximate it.
// APPROX_BITS wires code/rtl/approx_adder.sv (LOA) into the two correction
// subtractions. This is fairness-matrix design point E -- C1's "RIGHT"
// placement. Error injected here is purely ADDITIVE on the final result: it is
// applied after every multiplication, so nothing scales it up, and it does not
// enter any recurrence. C1 measures this site at roughly 20-30x lower output
// RMSE than the pre-adder site (design D) for the same injected magnitude.
//
// The first Genus run (2026-07-25) additionally showed the critical path runs
// through the alpha/xi correction-term hardware, so this is also the timing-
// critical region -- approximation here should buy delay as well as power.
//
// Subtraction is realized as addition of the negated operand, and it is that
// ADDER which is approximated -- the negation itself stays exact. APPROX_BITS=0
// collapses to exact adders and must reproduce the verified baseline exactly.
module correction_unit #(
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    parameter int APPROX_BITS = 0   // LOA lower-bit count; 0 = exact
) (
    input logic clk,
    input logic resetn,
    input logic en,

    input logic signed [CHAIN_WIDTH-1:0] chain_result,
    input logic signed [OUT_WIDTH-1:0]   alpha,
    input logic signed [OUT_WIDTH-1:0]   beta,

    output logic signed [OUT_WIDTH-1:0] c_corrected
);

    // c = chain - alpha - beta, staged as two approximate adds of negated
    // operands. Both subtractions are approximated because they are the same
    // physical adder resource in the correction stage; approximating only one
    // would not correspond to any real hardware saving.
    logic signed [OUT_WIDTH-1:0] neg_alpha, neg_beta;
    logic signed [OUT_WIDTH:0]   sum1, sum2;
    logic signed [OUT_WIDTH-1:0] diff;

    assign neg_alpha = -alpha;   // exact negation; only the ADD is approximated
    assign neg_beta  = -beta;

    approx_adder #(.WIDTH(OUT_WIDTH), .APPROX_BITS(APPROX_BITS)) u_sub_alpha (
        .a(OUT_WIDTH'(chain_result)), .b(neg_alpha), .sum(sum1));

    approx_adder #(.WIDTH(OUT_WIDTH), .APPROX_BITS(APPROX_BITS)) u_sub_beta (
        .a(sum1[OUT_WIDTH-1:0]), .b(neg_beta), .sum(sum2));

    assign diff = sum2[OUT_WIDTH-1:0];

    always_ff @(posedge clk) begin
        if (!resetn) c_corrected <= '0;
        else if (en) c_corrected <= diff;
    end

endmodule
