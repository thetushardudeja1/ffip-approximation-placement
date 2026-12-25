// Computes sum_{k even} v[k]*v[k+1] over a K-element vector -- the shared
// math structure behind BOTH correction terms in code/golden_model/ffip.py:
//     alpha[m] = sum_k a[m,k]*a[m,k+1]   (fed v_row = a_row)
//     beta[n]  = sum_k b[k,n]*b[k+1,n]   (fed v_row = a column of b)
//
// Reuses pe.sv itself, chained K/4 times exactly like mac_lane.sv's main
// datapath -- alpha/beta computation is structurally identical to the main
// MAC chain (pairwise multiply-accumulate with a chained carry), just
// operating on raw A_WIDTH-bit operands instead of pre-adder-widened
// X_WIDTH-bit sums. This is deliberate reuse, not coincidence: the same
// hardware block that multiplies-and-chains pre-adder pairs can multiply-
// and-chain raw pairs just by reparameterizing its operand width.
//
// Alpha depends only on the stationary row, so it is needed once per row. Beta
// depends only on the column and is shared by all rows. The streaming array
// systolic_array_ff.sv uses one shared unit for each of them.
// APPROX_BITS approximates the accumulation inside this unit's PEs -- C1's "xi"
// site. Only the alpha units receive a nonzero value here; the beta unit stays
// exact in all experiments.
//
// Unlike correction_unit.sv (which only SUBTRACTS the finished terms and is
// therefore a tiny slice of the design), this unit contains the multiplier and
// CSA-tree hardware, and the first Genus run showed the critical path running
// straight through it. It is where approximating the correction path can
// actually pay for itself.
module correction_term_unit #(
    parameter int K = 8,
    parameter int A_WIDTH = 8,
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    parameter int APPROX_BITS = 0
) (
    input logic clk,
    input logic resetn,
    input logic en,
    input logic load,

    input  logic signed [K-1:0][A_WIDTH-1:0] v_row,
    output logic signed [OUT_WIDTH-1:0] result,       // registered snapshot (see load)
    output logic signed [OUT_WIDTH-1:0] result_comb    // live combinational tap
);

    localparam int NUM_PE = K / 4;

    logic signed [CHAIN_WIDTH-1:0] chain [0:NUM_PE];
    assign chain[0] = '0;

    genvar i;
    generate
        for (i = 0; i < NUM_PE; i++) begin : g_pe
            pe #(.X_WIDTH(A_WIDTH), .Y_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                 .APPROX_BITS(APPROX_BITS)) pe_u (
                .clk, .resetn, .en,
                .x0(v_row[4*i+0]), .y0(v_row[4*i+1]),
                .x1(v_row[4*i+2]), .y1(v_row[4*i+3]),
                .chainin(chain[i]),
                .resulta(),
                .chainout(chain[i+1])
            );
        end
    endgenerate

    assign result_comb = OUT_WIDTH'(chain[NUM_PE]);

    // `result` is a same-edge-later snapshot of result_comb -- useful for a
    // future "latch once per row, hold across many columns" schedule, but
    // NOT what a same-cycle consumer (see lane_with_correction.sv, which
    // feeds mac_lane's correction_unit at the exact edge chain[NUM_PE]
    // becomes valid) should read: a consumer latching on the same edge
    // `load` fires would see this register's PRE-edge (previous) value,
    // one column stale. result_comb has no such hazard.
    always_ff @(posedge clk) begin
        if (!resetn) result <= '0;
        else if (load) result <= result_comb;
    end

endmodule
