// FREE-RUNNING restructured array (FIP / FFIP) -- one output column per cycle.
//
// Companion to baseline_array_ff.sv; see that file for WHY these exist. Short
// version: the stop-and-wait arrays retire one column every NUM_PE cycles, and
// NUM_PE is K/2 for the classic array but K/4 here, so every previous area
// comparison was between designs of different throughput. Free-running both
// sides makes raw area the fair comparison.
//
// ---------------------------------------------------------------------------
// SKEW, and why FIP and FFIP need different alignment
// ---------------------------------------------------------------------------
// The partial sum for column n enters PE 0 and moves one stage per cycle, so
// PE i must see column n's weights i cycles later than PE 0. Weights (b_row),
// weight deltas (y_row) and the col0 flag are therefore delayed by i for
// stage i. Activations (a_row) are stationary and need no skew.
//
// The two modes then have DIFFERENT pipeline depth per stage, because
// preadder.sv is combinational in FIP but REGISTERED in FFIP (the recurrence
// has to hold state):
//     FIP  : stage latency 1 (pe only)      -> chain[NUM_PE] at t = column t-NUM_PE
//     FFIP : stage latency 2 (preadder+pe)  -> chain[NUM_PE] at t = column t-1-NUM_PE
// The beta correction term is produced by a correction_term_unit, itself a chain
// of NUM_PE registered PEs with no pre-adder, so its output at t is column
// t-NUM_PE in BOTH modes. To meet the main chain at the correction stage it must
// therefore be delayed by ONE cycle in FFIP and ZERO in FIP:
//     localparam BETA_DELAY = (MODE == 1) ? 1 : 0;
// Getting this wrong does not break timing or elaboration -- it silently
// subtracts the wrong column's beta, which is why the test checks every output
// against the golden model rather than spot-checking.
//
// alpha is computed once per row in a prologue (a_row is constant across the
// columns of a run) and held, so it needs no alignment at all.
module systolic_array_ff #(
    parameter int MODE = 1,        // 0 = FIP, 1 = FFIP
    parameter int M = 3,
    parameter int K = 8,           // must be a multiple of 4
    parameter int A_WIDTH = 8,
    parameter int X_WIDTH = 9,
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    parameter int PREADD_APPROX_BITS = 0,   // site D
    parameter int CORR_APPROX_BITS   = 0,   // site E
    parameter int XI_APPROX_BITS     = 0,   // site XI (alpha compute)
    // FIX B: drop this many LSBs of the FFIP recurrence STATE. Attacks the
    // register cost that is 99.6% of FFIP's area gap. Only sane together with
    // re-seeding, which bounds how long the truncation error integrates.
    parameter int RECUR_TRUNC = 0,
    // FIX C: MARLIN approximate multipliers inside the restructured PE.
    // FIP's pre-adder already produces 9-bit operands, which is MARLIN's native
    // width -- so unlike the classic baseline there is no sign-extension and no
    // wasted multiplier width.
    parameter int MULT_KIND = 0,
    parameter int MARLIN_LEVEL = 0,
    // ⚠️ AREA PROBE ONLY -- see preadder.sv's PREADD_BYPASS comment. Builds a
    // functionally WRONG array whose only use is bounding what fused
    // add-multiply could recover. Guarded below so it cannot be set by accident.
    parameter int PREADD_BYPASS = 0
) (
    input logic clk,
    input logic resetn,
    input logic en,                 // run/stall the whole pipeline

    input logic signed [M-1:0][K-1:0][A_WIDTH-1:0] a_rows,  // stationary
    input logic signed [K-1:0][A_WIDTH-1:0]        b_row,   // column n at cycle n
    input logic signed [K-1:0][X_WIDTH-1:0]        y_row,   // FFIP deltas
    input logic col0,                                       // high on column 0

    // alpha prologue (shared unit, time-multiplexed over rows)
    input logic [((M > 1) ? $clog2(M) : 1)-1:0] alpha_row,
    input logic alpha_calc_en,
    input logic alpha_calc_load,

    output logic signed [M-1:0][OUT_WIDTH-1:0] c_out,
    output logic c_valid
);

    localparam int NUM_PE = K / 4;
    localparam int BETA_DELAY = (MODE == 1) ? 1 : 0;
    // main chain + correction register + output register
    localparam int LATENCY = ((MODE == 1) ? (NUM_PE + 2) : (NUM_PE + 1)) + 1;

    genvar i, m;

    // A build with the pre-adders bypassed computes WRONG RESULTS. It exists
    // only to bound the fused-add-multiply prize (see preadder.sv). Shout at
    // elaboration so it can never be mistaken for a design point in a log --
    // this is precisely the class of mistake that let a black-boxed netlist
    // produce four rounds of plausible-looking area numbers.
    if (PREADD_BYPASS != 0) begin : g_probe_warning
        initial begin
            $display("############################################################");
            $display("## PREADD_BYPASS=1: AREA PROBE BUILD -- ARITHMETIC IS WRONG.");
            $display("## Valid for area comparison ONLY. Never quote as a design.");
            $display("############################################################");
        end
    end

    // =====================================================================
    // Skew buffers, shared across all M lanes
    // =====================================================================
    // Stage i needs b/y slices [4i .. 4i+3] delayed by i, plus col0 delayed by i.
    // Built per-stage with depth i (triangular) rather than as one full-width
    // shift register so Genus can prune: a full-width chain keeps every slice
    // alive to the last stage. Cost grows with the SQUARE of chain depth, which
    // is another reason the restructured algebras benefit -- their chain is half
    // as deep as the classic one's.
    logic signed [NUM_PE-1:0][3:0][A_WIDTH-1:0] b_pe;
    logic signed [NUM_PE-1:0][3:0][X_WIDTH-1:0] y_pe;
    logic [NUM_PE-1:0] col0_pe;

    generate
        for (i = 0; i < NUM_PE; i++) begin : g_skew
            // Live taps kept separate from the registered stages: driving
            // element 0 of an array continuously while driving the rest
            // procedurally makes Icarus treat the whole array as a wire array.
            logic signed [3:0][A_WIDTH-1:0] bhead;
            logic signed [3:0][X_WIDTH-1:0] yhead;
            assign bhead = {b_row[4*i+3], b_row[4*i+2], b_row[4*i+1], b_row[4*i+0]};
            assign yhead = {y_row[4*i+3], y_row[4*i+2], y_row[4*i+1], y_row[4*i+0]};

            if (i == 0) begin : g_nodelay
                assign b_pe[i]    = bhead;
                assign y_pe[i]    = yhead;
                assign col0_pe[i] = col0;
            end else begin : g_delay
                logic signed [3:0][A_WIDTH-1:0] breg [1:i];
                logic signed [3:0][X_WIDTH-1:0] yreg [1:i];
                logic [1:i] creg;
                always_ff @(posedge clk) begin
                    if (!resetn) begin
                        for (int q = 1; q <= i; q++) begin
                            breg[q] <= '0;
                            yreg[q] <= '0;
                            creg[q] <= 1'b0;
                        end
                    end else if (en) begin
                        breg[1] <= bhead;
                        yreg[1] <= yhead;
                        creg[1] <= col0;
                        for (int q = 2; q <= i; q++) begin
                            breg[q] <= breg[q-1];
                            yreg[q] <= yreg[q-1];
                            creg[q] <= creg[q-1];
                        end
                    end
                end
                assign b_pe[i]    = breg[i];
                assign y_pe[i]    = yreg[i];
                assign col0_pe[i] = creg[i];
            end
        end
    endgenerate

    // =====================================================================
    // beta: computed on-chip from the streaming weight column, then aligned
    // =====================================================================
    // Its internal PE chain needs the same skew as the main datapath, so it is
    // fed the already-skewed slices reassembled into a full row.
    logic signed [K-1:0][A_WIDTH-1:0] b_skewed;
    generate
        for (i = 0; i < NUM_PE; i++) begin : g_bre
            assign b_skewed[4*i+0] = b_pe[i][0];
            assign b_skewed[4*i+1] = b_pe[i][1];
            assign b_skewed[4*i+2] = b_pe[i][2];
            assign b_skewed[4*i+3] = b_pe[i][3];
        end
    endgenerate

    logic signed [OUT_WIDTH-1:0] beta_comb;
    correction_term_unit #(.K(K), .A_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                           .OUT_WIDTH(OUT_WIDTH)) beta_unit (
        .clk, .resetn, .en(en), .load(en),
        .v_row(b_skewed),
        .result(), .result_comb(beta_comb)
    );

    logic signed [OUT_WIDTH-1:0] beta_aligned;
    generate
        if (BETA_DELAY == 0) begin : g_beta_now
            assign beta_aligned = beta_comb;
        end else begin : g_beta_dly
            logic signed [OUT_WIDTH-1:0] bdly [1:BETA_DELAY];
            always_ff @(posedge clk) begin
                if (!resetn) begin
                    for (int q = 1; q <= BETA_DELAY; q++) bdly[q] <= '0;
                end else if (en) begin
                    bdly[1] <= beta_comb;
                    for (int q = 2; q <= BETA_DELAY; q++) bdly[q] <= bdly[q-1];
                end
            end
            assign beta_aligned = bdly[BETA_DELAY];
        end
    endgenerate

    // =====================================================================
    // alpha: one shared unit, filled by a prologue, held for the whole run
    // =====================================================================
    logic signed [OUT_WIDTH-1:0] alpha_bus [M];

    logic signed [K-1:0][A_WIDTH-1:0] a_mux;
    assign a_mux = a_rows[alpha_row];

    logic signed [OUT_WIDTH-1:0] shared_alpha_comb;
    correction_term_unit #(.K(K), .A_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                           .OUT_WIDTH(OUT_WIDTH),
                           .APPROX_BITS(XI_APPROX_BITS)) alpha_unit_shared (
        .clk, .resetn, .en(alpha_calc_en), .load(alpha_calc_load),
        .v_row(a_mux),
        .result(), .result_comb(shared_alpha_comb)
    );

    logic signed [OUT_WIDTH-1:0] alpha_store [M];
    always_ff @(posedge clk) begin
        if (!resetn) begin
            for (int q = 0; q < M; q++) alpha_store[q] <= '0;
        end else if (alpha_calc_load) begin
            alpha_store[alpha_row] <= shared_alpha_comb;
        end
    end
    generate
        for (m = 0; m < M; m++) begin : g_afan
            assign alpha_bus[m] = alpha_store[m];
        end
    endgenerate

    // =====================================================================
    // lanes
    // =====================================================================
    generate
        for (m = 0; m < M; m++) begin : g_row
            logic signed [CHAIN_WIDTH-1:0] chain [0:NUM_PE];
            assign chain[0] = '0;

            for (i = 0; i < NUM_PE; i++) begin : g_pe
                logic signed [X_WIDTH-1:0] p_lo_a, p_hi_a, p_lo_b, p_hi_b;

                preadder #(.MODE(MODE), .A_WIDTH(A_WIDTH), .X_WIDTH(X_WIDTH),
                           .APPROX_BITS(PREADD_APPROX_BITS),
                           .RECUR_TRUNC(RECUR_TRUNC),
                           .PREADD_BYPASS(PREADD_BYPASS)) pre_a (
                    .clk, .resetn, .en(en), .col0(col0_pe[i]),
                    .a_lo(a_rows[m][4*i+0]), .a_hi(a_rows[m][4*i+1]),
                    .b_lo(b_pe[i][0]),       .b_hi(b_pe[i][1]),
                    .y_lo(y_pe[i][0]),       .y_hi(y_pe[i][1]),
                    .p_lo(p_lo_a), .p_hi(p_hi_a)
                );
                preadder #(.MODE(MODE), .A_WIDTH(A_WIDTH), .X_WIDTH(X_WIDTH),
                           .APPROX_BITS(PREADD_APPROX_BITS),
                           .RECUR_TRUNC(RECUR_TRUNC),
                           .PREADD_BYPASS(PREADD_BYPASS)) pre_b (
                    .clk, .resetn, .en(en), .col0(col0_pe[i]),
                    .a_lo(a_rows[m][4*i+2]), .a_hi(a_rows[m][4*i+3]),
                    .b_lo(b_pe[i][2]),       .b_hi(b_pe[i][3]),
                    .y_lo(y_pe[i][2]),       .y_hi(y_pe[i][3]),
                    .p_lo(p_lo_b), .p_hi(p_hi_b)
                );
                pe #(.X_WIDTH(X_WIDTH), .Y_WIDTH(X_WIDTH),
                     .CHAIN_WIDTH(CHAIN_WIDTH),
                     .MULT_KIND(MULT_KIND),
                     .MARLIN_LEVEL(MARLIN_LEVEL)) pe_u (
                    .clk, .resetn, .en(en),
                    .x0(p_lo_a), .y0(p_hi_a),
                    .x1(p_lo_b), .y1(p_hi_b),
                    .chainin(chain[i]),
                    .resulta(),
                    .chainout(chain[i+1])
                );
            end

            logic signed [OUT_WIDTH-1:0] c_corrected;
            correction_unit #(.CHAIN_WIDTH(CHAIN_WIDTH), .OUT_WIDTH(OUT_WIDTH),
                              .APPROX_BITS(CORR_APPROX_BITS)) corr_u (
                .clk, .resetn, .en(en),
                .chain_result(chain[NUM_PE]),
                .alpha(alpha_bus[m]), .beta(beta_aligned),
                .c_corrected
            );

            always_ff @(posedge clk) begin
                if (!resetn)   c_out[m] <= '0;
                else if (en)   c_out[m] <= c_corrected;
            end
        end
    endgenerate

    logic [$clog2(LATENCY+2)-1:0] fill;
    always_ff @(posedge clk) begin
        if (!resetn)                    fill <= '0;
        else if (en && fill < LATENCY)  fill <= fill + 1'b1;
    end
    assign c_valid = (fill == LATENCY);

endmodule
