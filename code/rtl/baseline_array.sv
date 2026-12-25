// CLASSIC systolic array -- fairness-matrix points A and B.
//
//     c[m,n] = sum_{k=0..K-1} a[m,k] * b[k,n]
//
// No pre-adder, no alpha/beta correction terms, no recurrence: the plain
// non-restructured reference that FFIP has to beat. Comparing this against
// systolic_array.sv (MODE=1) is what isolates FFIP's ALGEBRAIC gain --
// a headline number the earlier matrices never actually measured, because they
// used exact-FIP as their "A" and FIP is *already* restructured.
//
//   point A : MULT_KIND=0  -> exact multipliers
//   point B : MULT_KIND=1  -> MARLIN approximate multipliers (the real competitor)
//
// Multiplier budget, the crux of the FFIP claim:
//   this module   K/2 PEs x 2 multipliers = K multiplies per output
//   systolic_array K/4 PEs x 2 multipliers = K/2 multiplies per output
// so the classic array uses exactly twice the multipliers for the same K --
// but each is 8x8 rather than the pre-adder-widened 9x9, which is why the
// comparison has to be made on area/power and not on multiplier count alone.
//
// Control is deliberately simpler than systolic_array.sv's two-phase protocol
// (there is no recurrence to advance and no correction stage to time): assert
// mac_en for NUM_PE cycles to drain the chain, then load_out to latch.
module baseline_array #(
    parameter int M = 3,
    parameter int K = 8,                   // must be a multiple of 2
    parameter int A_WIDTH = 8,
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    parameter int MULT_KIND = 0,           // 0 = exact (A), 1 = MARLIN (B)
    parameter int MARLIN_LEVEL = 0,        // MARLIN's own level numbering; 0 = exact
    parameter logic [13:0] RES_MASK  = 14'h3FFF
) (
    input logic clk,
    input logic resetn,
    input logic mac_en,

    input logic signed [M-1:0][K-1:0][A_WIDTH-1:0] a_rows,
    input logic signed [K-1:0][A_WIDTH-1:0]        b_row,

    input  logic load_out,
    input  logic clear_out,
    output logic signed [M-1:0][OUT_WIDTH-1:0] c_out
);

    localparam int NUM_PE = K / 2;

    genvar m, i;
    generate
        for (m = 0; m < M; m++) begin : g_row
            logic signed [CHAIN_WIDTH-1:0] chain [0:NUM_PE];
            assign chain[0] = '0;

            for (i = 0; i < NUM_PE; i++) begin : g_pe
                baseline_pe #(.A_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                              .MULT_KIND(MULT_KIND), .MARLIN_LEVEL(MARLIN_LEVEL),
                              .RES_MASK(RES_MASK)) pe_u (
                    .clk, .resetn, .en(mac_en),
                    .a0(a_rows[m][2*i+0]), .b0(b_row[2*i+0]),
                    .a1(a_rows[m][2*i+1]), .b1(b_row[2*i+1]),
                    .chainin(chain[i]),
                    .resulta(),
                    .chainout(chain[i+1])
                );
            end

            accumulator #(.WIDTH(OUT_WIDTH)) acc_u (
                .clk, .resetn,
                .clear(clear_out), .load(load_out),
                .c_in(OUT_WIDTH'(chain[NUM_PE])),
                .c_out(c_out[m])
            );
        end
    endgenerate

endmodule
