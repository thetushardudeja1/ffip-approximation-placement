// Pre-adder stage feeding pe.sv, for one (k, k+1) index pair of one PE.
// Produces p_lo, p_hi = the two cross-summed operands that pe.sv multiplies
// together (mapped to its x0/y0 or x1/y1 port pair). Two structurally
// different modes, selected at compile time via MODE:
//
// FIP (MODE=0): fresh combinational cross-sum every cycle, recomputed from
//     scratch for whichever output column is currently being processed:
//         p_lo = a_lo + b_hi     (= a[m,k]   + b[k+1,n])
//         p_hi = a_hi + b_lo     (= a[m,k+1] + b[k,n])
//     Matches fip_matmul's p1/p2 in code/golden_model/ffip.py exactly.
//
// FFIP (MODE=1): running recurrence across output columns n, reusing the
//     previous column's sum instead of recomputing it (this is FFIP's actual
//     algebraic contribution over plain FIP). y_lo/y_hi are the precomputed
//     weight-side deltas y[k,n] = b[k,n]-b[k,n-1] (y[k,0] = b[k,0]) --
//     these depend only on the stationary weight matrix, so like beta/eta
//     they are precomputable offline, at zero runtime cost.
//         col0:  p_lo <= a_hi + y_lo,   p_hi <= a_lo + y_hi   (seed column)
//         n>0:   p_lo <= p_lo + y_lo,   p_hi <= p_hi + y_hi   (recurrence)
//     This telescopes to the exact same value as FIP's fresh sum every
//     column (validated bit-exact in code/golden_model/ffip.py's
//     _self_test). The compounding-error consequence of computing this via
//     a registered recurrence -- instead of a fresh recompute -- is the
//     subject of code/golden_model/c1_recurrence.py; fault-injection hooks
//     mirroring that study are a deliberate follow-up, not part of this
//     baseline.
// APPROX_BITS wires code/rtl/approx_adder.sv (LOA) into the pre-adder sums.
// This is fairness-matrix design point D -- C1's "WRONG" placement. The error
// injected here lands on an operand that is subsequently MULTIPLIED by the
// opposing operand, so it is amplified by roughly the magnitude of that operand
// (the (a+b~)(a'+b~') -> eps*(a'+b') term). In FFIP mode it is worse still: the
// sum is a registered recurrence, so an approximate adder here compounds across
// output columns (variance ~ n) rather than staying flat -- see
// code/golden_model/c1_recurrence.py. D exists to be measured and shown to be
// bad, not to be shipped. APPROX_BITS=0 collapses to the exact adder and must
// reproduce the verified baseline bit-for-bit.
module preadder #(
    parameter int MODE = 1,        // 0 = FIP, 1 = FFIP
    parameter int A_WIDTH = 8,
    parameter int X_WIDTH = 9,
    parameter int APPROX_BITS = 0, // LOA lower-bit count; 0 = exact
    // FFIP only: drop this many LSBs of the recurrence STATE (see the block
    // below). 0 = full-precision state, i.e. the verified baseline.
    parameter int RECUR_TRUNC = 0,
    // ⚠️⚠️ AREA PROBE ONLY -- PRODUCES WRONG RESULTS BY CONSTRUCTION. ⚠️⚠️
    //
    // Set to 1 to bypass the cross-sum entirely and pass the activation straight
    // through. The arithmetic is then meaningless; the ONLY purpose is to measure
    // what FIP's pre-adders cost in silicon, as
    //     area(FIP) - area(FIP with PREADD_BYPASS=1)
    // which is an exact UPPER BOUND on what any fusion technique (fused
    // add-multiply / direct Booth recoding of the sum) could ever recover. If
    // that bound is small, the Booth recoder is not worth building -- measuring
    // it first is much cheaper than finding out afterwards.
    //
    // 🔑 WHY IT SIGN-EXTENDS TO X_WIDTH RATHER THAN NARROWING THE OPERAND.
    // Deleting the adder would also narrow the multiplier operand from 9 bits to
    // 8, and multiplier area scales with the operand-width PRODUCT (9x9/8x8 =
    // 1.27x). A naive bypass would therefore charge the multiplier shrink to the
    // pre-adders and overstate the prize by more than the prize itself. Holding
    // X_WIDTH constant keeps the multipliers identical, so the measured delta is
    // the adders plus their nets and nothing else.
    //
    // The functional testbenches must never run with this set; it is guarded in
    // systolic_array_ff.sv and is not reachable from any fairness-matrix point.
    //
    // MODES:
    //   0 = normal (the real design)
    //   1 = pass-through. LOOSE bound: `b_hi` loses its only consumer, so Genus
    //       also prunes the weight skew buffers and part of the b distribution
    //       network. Measured -23.8% at M=16/K=16, but cells fell 21.9% and NET
    //       area 22.6%, far more than 256 nine-bit adders (~5000 um^2, ~8%) can
    //       explain -- so this is a hard ceiling, not the recoverable prize.
    //   2 = bitwise XOR. TIGHT bound, and the one that actually answers the Fix D
    //       question: same operand width, BOTH operands still live (nothing
    //       upstream is pruned), but the CARRY CHAIN is gone. XOR is precisely
    //       the sum bit of an adder without carry propagation, so
    //           area(mode 0) - area(mode 2)
    //       isolates the carry-propagate hardware that carry-free redundant
    //       addition (Tsoumanis, TCAS-I 2014; He & Chang, TCAS-I 2009) removes.
    parameter int PREADD_BYPASS = 0
) (
    input logic clk,
    input logic resetn,
    input logic en,

    // FIP-mode operands (unused when MODE=1)
    input logic signed [A_WIDTH-1:0] a_lo, a_hi,
    input logic signed [A_WIDTH-1:0] b_lo, b_hi,

    // FFIP-mode operands (unused when MODE=0)
    input logic col0,                          // asserted on output column n=0
    input logic signed [X_WIDTH-1:0] y_lo, y_hi,

    output logic signed [X_WIDTH-1:0] p_lo, p_hi
);

    // Every sum below goes through approx_adder rather than a bare `+`, so the
    // exact and approximate variants share one structure. approx_adder returns
    // X_WIDTH+1 bits; the pre-adder result is defined as X_WIDTH bits, so the
    // top bit is dropped -- identical truncation to what the original `+` did.
    generate
        if (PREADD_BYPASS == 2) begin : g_area_probe_xor
            // Carry-free stand-in: XOR is an adder's sum bit with the carry
            // chain deleted. Both operands stay live, so the weight skew
            // buffers and b distribution are NOT pruned, and the delta against
            // MODE 0 is the carry-propagate hardware alone.
            // Mode-aware, because the two algebras feed the pre-adder from
            // DIFFERENT sources: FIP consumes the streamed weights b, FFIP
            // consumes the weight deltas y. XOR-ing against the wrong one would
            // leave the real operand dead and re-introduce the very pruning
            // this probe exists to avoid.
            // ⚠️ Even so, only the FIP delta is meaningful for Fix D: in FFIP
            // this also removes the recurrence REGISTER, so its delta mixes two
            // effects and must not be read as a carry-chain cost.
            if (MODE == 0) begin : g_xor_fip
                assign p_lo = X_WIDTH'(a_lo) ^ X_WIDTH'(b_hi);
                assign p_hi = X_WIDTH'(a_hi) ^ X_WIDTH'(b_lo);
            end else begin : g_xor_ffip
                assign p_lo = X_WIDTH'(a_hi) ^ y_lo;
                assign p_hi = X_WIDTH'(a_lo) ^ y_hi;
            end
        end else if (PREADD_BYPASS != 0) begin : g_area_probe
            // No adder, no register, same operand width. See the parameter's
            // comment -- this build is arithmetically wrong on purpose.
            assign p_lo = X_WIDTH'(a_lo);
            assign p_hi = X_WIDTH'(a_hi);
        end else if (MODE == 0) begin : g_fip
            logic signed [X_WIDTH:0] sum_lo, sum_hi;

            approx_adder #(.WIDTH(X_WIDTH), .APPROX_BITS(APPROX_BITS)) u_add_lo (
                .a(X_WIDTH'(a_lo)), .b(X_WIDTH'(b_hi)), .sum(sum_lo));
            approx_adder #(.WIDTH(X_WIDTH), .APPROX_BITS(APPROX_BITS)) u_add_hi (
                .a(X_WIDTH'(a_hi)), .b(X_WIDTH'(b_lo)), .sum(sum_hi));

            assign p_lo = sum_lo[X_WIDTH-1:0];
            assign p_hi = sum_hi[X_WIDTH-1:0];
        end else begin : g_ffip
            logic signed [X_WIDTH-1:0] reg_lo, reg_hi;

            // Select the addend BEFORE the adder rather than instantiating a
            // separate adder for the seed and the recurrence: col0 adds
            // y to the sign-extended activation, every later column adds y to
            // the running register. Same arithmetic as the original two-branch
            // form, but one adder per lane instead of two -- which also means
            // ONE approximate adder sits in the recurrence, matching the
            // c1_recurrence.py model of a single compounding error source.
            logic signed [X_WIDTH-1:0] base_lo, base_hi;
            logic signed [X_WIDTH:0]   sum_lo, sum_hi;

            assign base_lo = col0 ? X_WIDTH'(a_hi) : reg_lo;
            assign base_hi = col0 ? X_WIDTH'(a_lo) : reg_hi;

            approx_adder #(.WIDTH(X_WIDTH), .APPROX_BITS(APPROX_BITS)) u_add_lo (
                .a(base_lo), .b(y_lo), .sum(sum_lo));
            approx_adder #(.WIDTH(X_WIDTH), .APPROX_BITS(APPROX_BITS)) u_add_hi (
                .a(base_hi), .b(y_hi), .sum(sum_hi));

            // ---- RECUR_TRUNC: narrow the recurrence STATE ------------------
            // FFIP's ASIC penalty is its recurrence registers: measured
            // +2447 flops (+86%) over FIP at M=16/K=16, which is 99.6% of the
            // whole area gap. Those registers are M*(K/2)*2*X_WIDTH bits, so
            // dropping T LSBs of state removes M*(K/2)*2*T flops -- at M=16,
            // K=16, T=4 that is 1024 of FFIP's ~5286 flops.
            //
            // The low bits are forced to zero rather than the register being
            // declared narrower, so the arithmetic stays X_WIDTH-wide and Genus
            // prunes the constant-zero flops itself. Keeps this a one-parameter
            // change with no re-plumbing.
            //
            // ⚠️ This IS approximation at site D, the amplified site, and it
            // accumulates in the recurrence like any other error there -- so it
            // is only sane in combination with re-seeding (SA_RESEED_R), which
            // bounds the integration window. T and R are a two-parameter space.
            logic signed [X_WIDTH-1:0] next_lo, next_hi;
            if (RECUR_TRUNC == 0) begin : g_full_state
                assign next_lo = sum_lo[X_WIDTH-1:0];
                assign next_hi = sum_hi[X_WIDTH-1:0];
            end else begin : g_trunc_state
                assign next_lo = {sum_lo[X_WIDTH-1:RECUR_TRUNC],
                                  {RECUR_TRUNC{1'b0}}};
                assign next_hi = {sum_hi[X_WIDTH-1:RECUR_TRUNC],
                                  {RECUR_TRUNC{1'b0}}};
            end

            always_ff @(posedge clk) begin
                if (!resetn) begin
                    reg_lo <= '0;
                    reg_hi <= '0;
                end else if (en) begin
                    reg_lo <= next_lo;
                    reg_hi <= next_hi;
                end
            end

            assign p_lo = reg_lo;
            assign p_hi = reg_hi;
        end
    endgenerate

endmodule
