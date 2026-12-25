// One full output lane: computes C[m,n] = sum_k a[m,k]*b[k,n] via the
// FIP/FFIP restructuring, for a fixed row m, processing output columns n
// sequentially in time (matching FFIP's temporal free-running recurrence --
// see preadder.sv). K must be a multiple of 4: each PE (pe.sv) consumes two
// pre-adder pairs (four k-indices) per cycle, so this lane instantiates
// K/4 preadder-pairs + PEs, chained via pe.sv's chainin/chainout ripple,
// followed by correction_unit.sv (alpha/beta subtraction) and
// accumulator.sv (final output register).
//
// Port a_row/b_row/y_row present both FIP- and FFIP-relevant operand groups
// unconditionally (mirroring preadder.sv's own "unused when MODE=x" ports)
// since MODE is a compile-time choice, not a runtime one -- only one group
// is actually wired internally per generate branch.
//
// alpha/beta are supplied externally rather than computed here: alpha
// (row-side, runtime/xi) and beta (column-side, offline/eta) each need
// their own small accumulation unit over a[m,:] or b[:,n], which is
// deliberately out of scope for this first lane -- see the follow-up task
// for an alpha_unit/beta_unit. This lane's job is proving the pre-adder ->
// PE chain -> correction -> accumulate datapath is wired correctly; feeding
// it real vs. golden-model alpha/beta lets us verify that in isolation.
//
// recur_en and mac_en are deliberately separate enables, not one shared
// `en`: the FFIP recurrence in preadder.sv advances its state on every
// cycle it's enabled (that's what makes it a recurrence), while the PE
// chain takes NUM_PE cycles to ripple a result through. Driving both from
// one enable would either advance the recurrence to a new output column
// before the current one has finished draining through the chain (mixing
// partial sums from two different columns), or stall the recurrence itself
// while trying to hold it steady. The intended baseline protocol is
// two-phase: pulse recur_en for exactly one cycle to advance to column n
// (holding mac_en low), then pulse mac_en for NUM_PE consecutive cycles
// with recur_en low to drain that column's result through the chain. This
// is a stop-and-wait schedule, not the free-running back-to-back-columns
// throughput FFIP is capable of -- sufficient for a first functional
// correctness gate; pipelining columns back-to-back is a later throughput
// optimization, not part of this baseline.
module mac_lane #(
    parameter int MODE = 1,        // 0 = FIP, 1 = FFIP
    parameter int K = 8,           // must be a multiple of 4
    parameter int A_WIDTH = 8,
    parameter int X_WIDTH = 9,
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    // C1 approximation-placement knobs, deliberately INDEPENDENT so the
    // fairness matrix can isolate placement as the only variable:
    //   A (exact) : PREADD_APPROX_BITS=0, CORR_APPROX_BITS=0
    //   D (wrong) : PREADD_APPROX_BITS=L, CORR_APPROX_BITS=0
    //   E (right) : PREADD_APPROX_BITS=0, CORR_APPROX_BITS=L
    // A single shared knob would make D and E inseparable and defeat the point.
    parameter int PREADD_APPROX_BITS = 0,
    parameter int CORR_APPROX_BITS   = 0
) (
    input logic clk,
    input logic resetn,
    input logic recur_en,
    input logic mac_en,
    input logic corr_en,
    input logic col0,

    input logic signed [K-1:0][A_WIDTH-1:0] a_row,
    input logic signed [K-1:0][A_WIDTH-1:0] b_row,   // FIP: raw b[:,n]
    input logic signed [K-1:0][X_WIDTH-1:0] y_row,   // FFIP: y[:,n] deltas

    input logic signed [OUT_WIDTH-1:0] alpha,
    input logic signed [OUT_WIDTH-1:0] beta,

    input  logic load_out,
    input  logic clear_out,
    output logic signed [OUT_WIDTH-1:0] c_out
);

    localparam int NUM_PE = K / 4;

    logic signed [CHAIN_WIDTH-1:0] chain [0:NUM_PE];
    assign chain[0] = '0;

    genvar i;
    generate
        for (i = 0; i < NUM_PE; i++) begin : g_pe
            logic signed [X_WIDTH-1:0] p_lo_a, p_hi_a, p_lo_b, p_hi_b;

            preadder #(.MODE(MODE), .A_WIDTH(A_WIDTH), .X_WIDTH(X_WIDTH),
                       .APPROX_BITS(PREADD_APPROX_BITS)) pre_a (
                .clk, .resetn, .en(recur_en), .col0,
                .a_lo(a_row[4*i+0]), .a_hi(a_row[4*i+1]),
                .b_lo(b_row[4*i+0]), .b_hi(b_row[4*i+1]),
                .y_lo(y_row[4*i+0]), .y_hi(y_row[4*i+1]),
                .p_lo(p_lo_a), .p_hi(p_hi_a)
            );
            preadder #(.MODE(MODE), .A_WIDTH(A_WIDTH), .X_WIDTH(X_WIDTH),
                       .APPROX_BITS(PREADD_APPROX_BITS)) pre_b (
                .clk, .resetn, .en(recur_en), .col0,
                .a_lo(a_row[4*i+2]), .a_hi(a_row[4*i+3]),
                .b_lo(b_row[4*i+2]), .b_hi(b_row[4*i+3]),
                .y_lo(y_row[4*i+2]), .y_hi(y_row[4*i+3]),
                .p_lo(p_lo_b), .p_hi(p_hi_b)
            );
            pe #(.X_WIDTH(X_WIDTH), .Y_WIDTH(X_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH)) pe_u (
                .clk, .resetn, .en(mac_en),
                .x0(p_lo_a), .y0(p_hi_a),
                .x1(p_lo_b), .y1(p_hi_b),
                .chainin(chain[i]),
                .resulta(),
                .chainout(chain[i+1])
            );
        end
    endgenerate

    logic signed [OUT_WIDTH-1:0] c_corrected;
    correction_unit #(.CHAIN_WIDTH(CHAIN_WIDTH), .OUT_WIDTH(OUT_WIDTH),
                      .APPROX_BITS(CORR_APPROX_BITS)) corr_u (
        .clk, .resetn, .en(corr_en),
        .chain_result(chain[NUM_PE]),
        .alpha, .beta,
        .c_corrected
    );

    accumulator #(.WIDTH(OUT_WIDTH)) acc_u (
        .clk, .resetn,
        .clear(clear_out), .load(load_out),
        .c_in(c_corrected),
        .c_out
    );

endmodule
