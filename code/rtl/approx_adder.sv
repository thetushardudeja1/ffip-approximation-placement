// Parameterizable approximate adder — Lower-part OR Adder (LOA), the standard
// design from Mahdiani et al., "Bio-Inspired Imprecise Computational Blocks..."
// (IEEE TCAS-I 2010). Reused, NOT novel: it is the C2 approximation knob whose
// PLACEMENT (pre-adder path vs correction/accumulate path) is the thing under
// study, per C1. Swappable later for an EvoApproxLib / AxOSyn operator without
// touching the datapath that instantiates it.
//
// LOA structure for APPROX_BITS = L on WIDTH-bit signed operands:
//   - lower L bits: sum[i] = a[i] | b[i]     (no carry chain computed -> the
//                                             area/power/delay saving)
//   - carry into the exact upper part: (a[L-1] & b[L-1])   (approximate)
//   - upper (WIDTH-L) bits: exact SIGNED add of the upper slices + that carry
// APPROX_BITS = 0 collapses to an exact signed adder (the baseline / design A).
//
// sum is WIDTH+1 bits (holds the true carry-out / sign-extended result), so the
// exact case is bit-accurate and the approximate case only ever perturbs the
// low L bits + the one approximate carry.
module approx_adder #(
    parameter int WIDTH = 9,
    parameter int APPROX_BITS = 0        // L: number of low bits approximated (0 = exact)
) (
    input  logic [WIDTH-1:0] a,
    input  logic [WIDTH-1:0] b,
    output logic signed [WIDTH:0] sum
);

    generate
        if (APPROX_BITS <= 0) begin : g_exact
            assign sum = $signed(a) + $signed(b);
        end else begin : g_loa
            // Clamp to WIDTH-1 so at least one exact upper bit (and the sign)
            // always survives. Without this, a sweep that applies the same L to
            // sites of different widths (the 9-bit pre-adder vs the 23/28-bit
            // correction and accumulation adders) would generate an illegal
            // negative-width vector for the narrow site.
            localparam int L = (APPROX_BITS >= WIDTH) ? (WIDTH - 1) : APPROX_BITS;
            localparam int U = WIDTH - L;             // exact upper bits (>= 1)

            logic [L-1:0]        lower;
            logic                carry_approx;
            logic signed [U:0]   upper;               // U+1 bits (room for carry/sign)

            assign lower        = a[L-1:0] | b[L-1:0];
            assign carry_approx = a[L-1] & b[L-1];
            assign upper        = $signed(a[WIDTH-1:L]) + $signed(b[WIDTH-1:L])
                                  + $signed({1'b0, carry_approx});
            assign sum          = {upper, lower};     // (U+1) + L = WIDTH+1 bits
        end
    endgenerate

endmodule
