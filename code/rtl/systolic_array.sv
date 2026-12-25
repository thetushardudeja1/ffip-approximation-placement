// Full systolic array: M output rows processed in parallel (spatial
// replication), each streaming output columns n=0..N-1 in time exactly like
// mac_lane.sv does alone. This is the actual "array" in systolic array --
// mac_lane.sv/lane_with_correction.sv were a single lane of it.
//
// Weight-stationary sharing, not naive per-row duplication: b_row/y_row are
// a SINGLE shared input (the same weight column feeds every row this
// cycle), and beta -- which depends only on that shared weight column, not
// on any row's activations -- is computed by exactly ONE beta_unit and
// broadcast to all M rows' correction stages. Duplicating a beta_unit per
// row (as a naive "just instantiate lane_with_correction M times" approach
// would) would be M times the hardware for a value that's identical across
// all M rows every cycle -- wasted area for zero benefit. alpha, by
// contrast, genuinely differs per row (it depends on that row's own
// activations), so it does get one alpha_unit per row.
//
// Same two-phase stop-and-wait control (recur_en/mac_en/corr_en/col0,
// load_out/clear_out) as mac_lane.sv, broadcast to every row -- all M rows
// advance through pre-adder/chain/correction/accumulate in lockstep, since
// they're all processing the same output column n at the same time (only
// the row-specific activation data differs).
//
// ALPHA_REUSE (2026-07-25): RESOLVED. alpha_unit was recomputing the identical
// value every column -- correct but wasteful, since a_row is constant across all
// N columns of a run. An earlier attempt at gating it produced a bug that was
// abandoned as "not understood": the alpha chain register appeared to keep
// changing across columns even with `en` probed at 0.
//
// Root cause: correction_term_unit is a PIPELINE of NUM_PE *registered* PEs --
// its `result_comb` port taps pe.chainout, which is a REGISTER, not
// combinational logic. The chain therefore needs NUM_PE mac_en pulses to fill
// before it holds the true alpha. The earlier sticky flag rose too early and
// froze the pipeline PART-WAY THROUGH filling, so the held value was a partial
// sum, and the "changing while disabled" symptom was the chain still draining.
// Gating on `corr_en && col0` -- i.e. only after that column's NUM_PE pulses
// have already occurred -- is the correct point. Verified 216/216 bit-exact
// (6 seeds x 2 algebras x 18 outputs) with ALPHA_REUSE=1.
//
// NOTE on comment wording: avoid starting a comment with "synthesis" followed by
// punctuation -- Genus parses `// synthesis ...` as a synthesis PRAGMA and
// emitted "Unrecognized Synthesis pragma_name [VLOGPT-502]" on an earlier
// version of this header.
module systolic_array #(
    parameter int MODE = 1,        // 0 = FIP, 1 = FFIP
    parameter int M = 3,            // number of output rows
    parameter int K = 8,           // must be a multiple of 4
    parameter int A_WIDTH = 8,
    parameter int X_WIDTH = 9,
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    // Fairness-matrix selectors, passed straight through to every lane. See
    // mac_lane.sv for the A/D/E encoding. Kept independent so synthesis can
    // build each design point from this one top level.
    parameter int PREADD_APPROX_BITS = 0,   // site D  (C1: WRONG place — amplified)
    parameter int CORR_APPROX_BITS   = 0,   // site E  (correction SUBTRACT only)
    // site XI: approximate the alpha/xi COMPUTE (correction_term_unit's PEs).
    // Applied to the per-row alpha_units ONLY, never the shared beta_unit —
    // beta/eta comes from stationary weights and is precomputed offline and
    // exact at zero runtime cost, so approximating it would model hardware that
    // does not exist. This is the additive-error site that actually carries
    // significant hardware (multipliers + CSA trees) and sits on the critical
    // path, unlike site E which only subtracts finished terms.
    parameter int XI_APPROX_BITS     = 0,
    // Power optimization: compute each row's alpha ONCE (column 0) and hold it,
    // instead of recomputing the identical value every column. Off by default
    // so the verified baseline is untouched; see the ALPHA_REUSE block below.
    parameter bit ALPHA_REUSE = 0,
    // AREA optimization, and the one that decides whether FFIP can beat a
    // classic array at all. See the ALPHA_SHARED block below for the multiplier
    // arithmetic. Off by default so the verified baseline is untouched.
    parameter bit ALPHA_SHARED = 0
) (
    input logic clk,
    input logic resetn,
    input logic recur_en,
    input logic mac_en,
    input logic corr_en,
    input logic col0,

    input logic signed [M-1:0][K-1:0][A_WIDTH-1:0] a_rows,   // per-row activations
    input logic signed [K-1:0][A_WIDTH-1:0] b_row,           // shared weight column
    input logic signed [K-1:0][X_WIDTH-1:0] y_row,           // shared weight deltas

    // ---- ALPHA_SHARED prologue control (ignored when ALPHA_SHARED = 0) ------
    // Kept as external inputs rather than an internal FSM to match this module's
    // existing style: every phase here is sequenced by the testbench
    // (recur_en/mac_en/corr_en/col0/load_out), and the array is a pure datapath.
    input logic [((M > 1) ? $clog2(M) : 1)-1:0] alpha_row,  // which row to compute
    input logic alpha_calc_en,                              // chain-advance pulse
    input logic alpha_calc_load,                            // latch into the store

    input  logic load_out,
    input  logic clear_out,
    output logic signed [M-1:0][OUT_WIDTH-1:0] c_out
);

    logic signed [OUT_WIDTH-1:0] beta_comb;
    correction_term_unit #(.K(K), .A_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                            .OUT_WIDTH(OUT_WIDTH)) beta_unit (
        .clk, .resetn, .en(mac_en), .load(corr_en),
        .v_row(b_row),
        .result(), .result_comb(beta_comb)
    );

    // alpha value feeding each row's correction stage, however it was produced.
    logic signed [M-1:0][OUT_WIDTH-1:0] alpha_bus;

    // =====================================================================
    // ALPHA_SHARED: ONE alpha unit time-multiplexed across the M rows
    // =====================================================================
    // WHY THIS EXISTS. Counting multipliers in this design (mac_lane chains K/4
    // PEs, correction_term_unit also chains K/4 PEs, each pe.sv holding 2):
    //     classic baseline_array : M*K
    //     FFIP main datapath     : M*K/2
    //     FFIP per-row alphas    : M*K/2      <-- as expensive as the datapath
    //     FFIP shared beta       : K/2
    //     FFIP total             : M*K + K/2
    // So with one alpha unit PER ROW, FFIP has MORE multipliers than the classic
    // array for every M and every K -- the per-row alpha hardware costs exactly
    // as much as the main datapath it is supposed to halve. Synthesis confirmed
    // it: 11247 um^2 / 4.280 mW for exact FFIP vs 7017 / 2.911 for the classic
    // array at M=3, K=8. Scaling the array cannot fix that; it is structural.
    //
    // But alpha_i is computed ONCE PER ROW and reused across all N columns, so it
    // never needed M always-on replicas -- exactly the argument that already
    // justifies a single shared beta_unit. Time-multiplexing one unit across the
    // rows gives:
    //     FFIP total = M*K/2 + K/2 + K/2 = M*K/2 + K
    // which beats the classic M*K whenever M > 2:
    //     M=3,  K=8  ->  20 vs  24 mults  (-17%)
    //     M=8,  K=16 ->  80 vs 128        (-37%)
    //     M=16, K=16 -> 144 vs 256        (-44%, approaching the ideal -50%)
    //
    // COST: an M-deep alpha store (M*OUT_WIDTH flops) plus a row mux, and a
    // prologue of M*(K/4) cycles per run to fill the store. The prologue is
    // amortized over all N columns and is 6 cycles at M=3, K=8.
    //
    // NO EXPLICIT FLUSH IS NEEDED between rows even though correction_term_unit
    // is a pipeline: each PE recomputes from its own (constant-per-row) inputs,
    // so after K/4 pulses with a new v_row every stage holds that row's value and
    // the previous row's data is gone. This is the same reason the per-column
    // version works, and the same K/4-pulse fill latency that the ALPHA_REUSE
    // investigation turned on -- see the note below.
    generate
    if (ALPHA_SHARED) begin : g_alpha_shared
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

        // Unpacked so the variable-index WRITE below is legal. (Writing through a
        // variable index into a *packed* array is what Icarus rejects, which is
        // why systolic_array_tb.sv cannot run locally.)
        logic signed [OUT_WIDTH-1:0] alpha_store [M];
        always_ff @(posedge clk) begin
            if (!resetn) begin
                for (int i = 0; i < M; i++) alpha_store[i] <= '0;
            end else if (alpha_calc_load) begin
                alpha_store[alpha_row] <= shared_alpha_comb;
            end
        end

        for (genvar mm = 0; mm < M; mm++) begin : g_alpha_fanout
            assign alpha_bus[mm] = alpha_store[mm];
        end
    end
    endgenerate

    genvar m;
    generate
        for (m = 0; m < M; m++) begin : g_row
            // ---- per-row alpha unit (only when NOT sharing) -------------------
            // ALPHA_SHARED replaces all M of these with one time-multiplexed unit
            // above, so building them here as well would defeat the entire point.
            if (!ALPHA_SHARED) begin : g_alpha_per_row
            logic signed [OUT_WIDTH-1:0] alpha_comb, alpha_reg, alpha_sel;
            logic alpha_done;
            logic alpha_en, alpha_load;

            // ---- ALPHA_REUSE ------------------------------------------------
            // a_row is constant for all N columns of a run, so alpha[m] is the
            // same value every column. The baseline recomputes it N times.
            //
            // KEY TIMING FACT (this is what the earlier attempt got wrong):
            // correction_term_unit is a PIPELINE of NUM_PE registered PEs, not
            // combinational logic — `result_comb` taps pe.chainout, which is a
            // REGISTER. The chain needs NUM_PE mac_en pulses to fill before it
            // holds the true alpha. So the "stop clocking it" flag must not rise
            // until the chain has fully drained; raising it early freezes the
            // pipeline mid-fill and holds a partial sum. Gating on corr_en of
            // column 0 (i.e. after that column's NUM_PE mac_en pulses have
            // already happened) is the correct point.
            //
            // Same-edge care: during column 0 the consumer must read the LIVE
            // tap (alpha_comb), because alpha_reg only becomes valid on the very
            // edge corr_en fires. From column 1 on it reads the held register.
            if (ALPHA_REUSE) begin : g_alpha_reuse
                always_ff @(posedge clk) begin
                    if (!resetn)                alpha_done <= 1'b0;
                    else if (corr_en && col0)   alpha_done <= 1'b1;
                end
                assign alpha_en   = mac_en && !alpha_done;   // stop toggling once held
                assign alpha_load = corr_en && col0;         // latch exactly once
                assign alpha_sel  = alpha_done ? alpha_reg : alpha_comb;
            end else begin : g_alpha_recompute
                assign alpha_done = 1'b0;
                assign alpha_en   = mac_en;
                assign alpha_load = corr_en;
                assign alpha_sel  = alpha_comb;
            end

            correction_term_unit #(.K(K), .A_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                                    .OUT_WIDTH(OUT_WIDTH),
                                    .APPROX_BITS(XI_APPROX_BITS)) alpha_unit (
                .clk, .resetn, .en(alpha_en), .load(alpha_load),
                .v_row(a_rows[m]),
                .result(alpha_reg), .result_comb(alpha_comb)
            );

            assign alpha_bus[m] = alpha_sel;
            end

            mac_lane #(.MODE(MODE), .K(K), .A_WIDTH(A_WIDTH), .X_WIDTH(X_WIDTH),
                       .CHAIN_WIDTH(CHAIN_WIDTH), .OUT_WIDTH(OUT_WIDTH),
                       .PREADD_APPROX_BITS(PREADD_APPROX_BITS),
                       .CORR_APPROX_BITS(CORR_APPROX_BITS)) lane (
                .clk, .resetn, .recur_en, .mac_en, .corr_en, .col0,
                .a_row(a_rows[m]), .b_row, .y_row,
                .alpha(alpha_bus[m]), .beta(beta_comb),
                .load_out, .clear_out, .c_out(c_out[m])
            );
        end
    endgenerate

endmodule
