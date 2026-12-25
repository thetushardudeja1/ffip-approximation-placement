// FREE-RUNNING classic (non-restructured) array -- fairness-matrix point A,
// rebuilt so it produces ONE output column PER CYCLE instead of stalling for
// NUM_PE cycles per column.
//
// ⚠️ WHY THIS EXISTS -- it fixes a flaw that inverted a headline result.
// The stop-and-wait arrays (baseline_array.sv / systolic_array.sv) drain their
// whole PE chain before starting the next column, so cycles-per-column equals
// the chain depth. The classic lane chains K/2 PEs; the FIP/FFIP lane chains
// only K/4 (each restructured multiply covers two k-indices). So the classic
// array needed 2x the cycles per column, and every area comparison made against
// it silently compared designs of DIFFERENT THROUGHPUT. At M=16,K=16 that made
// FFIP look 6.7% WORSE on raw area when, normalized by throughput
// (area x cycles/column), it was 1.87x BETTER. The sign of the conclusion
// depended entirely on the omission.
// Making both designs free-running removes the confound at the source: both
// then retire one column per cycle, and raw area IS the fair comparison.
//
// HOW: the chain is already a register per PE, so it is physically a pipeline --
// it was just being used as a drain-and-refill accumulator. To pipeline it, the
// operands must be SKEWED. The partial sum for column n enters PE 0 at cycle n
// and reaches PE i at cycle n+i, so PE i must see that column's weights delayed
// by i cycles. Activations need no skew: a_rows is stationary across columns.
//
// The skew buffer is deliberately built per-PE with depth i (a triangular
// structure) rather than as one full-width shift register: PE i needs only its
// own two weight slices, and a full-width register chain would keep every slice
// alive to the last stage, so Genus could not prune it. Cost here is
// A_WIDTH * NUM_PE * (NUM_PE-1) bits, SHARED across all M lanes.
// Note this cost grows with the SQUARE of chain depth, so it too favours the
// restructured algebras -- their chain is half as deep.
module baseline_array_ff #(
    parameter int M = 3,
    parameter int K = 8,                   // must be a multiple of 2
    parameter int A_WIDTH = 8,
    parameter int CHAIN_WIDTH = 23,
    parameter int OUT_WIDTH = 28,
    parameter int MULT_KIND = 0,           // 0 = exact (A), 1 = MARLIN (B)
    parameter int MARLIN_LEVEL = 0,
    parameter logic [13:0] RES_MASK = 14'h3FFF
) (
    input logic clk,
    input logic resetn,
    input logic en,                        // run/stall for the whole pipeline

    input logic signed [M-1:0][K-1:0][A_WIDTH-1:0] a_rows,  // stationary
    input logic signed [K-1:0][A_WIDTH-1:0]        b_row,   // column n at cycle n

    output logic signed [M-1:0][OUT_WIDTH-1:0] c_out,
    output logic c_valid
);

    localparam int NUM_PE = K / 2;
    // PE chain contributes NUM_PE cycles, the output register one more.
    localparam int LATENCY = NUM_PE + 1;

    // ---- weight skew buffer (shared by all M lanes) -----------------------
    // b_pe[i] = the two weight slices PE i consumes, delayed by i cycles.
    logic signed [NUM_PE-1:0][1:0][A_WIDTH-1:0] b_pe;

    genvar i, j, m;
    generate
        for (i = 0; i < NUM_PE; i++) begin : g_bskew
            // Stage 0 is the live input and MUST be a separate signal from the
            // registered stages: driving element 0 of an array with a continuous
            // `assign` while driving the rest procedurally makes Icarus treat the
            // whole array as a wire array ("Unable to assign words of unresolved
            // wire array"). Splitting head/dreg keeps each object single-driver.
            logic signed [1:0][A_WIDTH-1:0] head;
            assign head = {b_row[2*i+1], b_row[2*i]};

            if (i == 0) begin : g_nodelay
                assign b_pe[i] = head;          // PE 0 sees the current column
            end else begin : g_delay
                logic signed [1:0][A_WIDTH-1:0] dreg [1:i];
                always_ff @(posedge clk) begin
                    if (!resetn) begin
                        for (int q = 1; q <= i; q++) dreg[q] <= '0;
                    end else if (en) begin
                        dreg[1] <= head;
                        for (int q = 2; q <= i; q++) dreg[q] <= dreg[q-1];
                    end
                end
                assign b_pe[i] = dreg[i];
            end
        end
    endgenerate

    // ---- lanes -------------------------------------------------------------
    generate
        for (m = 0; m < M; m++) begin : g_row
            logic signed [CHAIN_WIDTH-1:0] chain [0:NUM_PE];
            assign chain[0] = '0;

            for (i = 0; i < NUM_PE; i++) begin : g_pe
                baseline_pe #(.A_WIDTH(A_WIDTH), .CHAIN_WIDTH(CHAIN_WIDTH),
                              .MULT_KIND(MULT_KIND), .MARLIN_LEVEL(MARLIN_LEVEL),
                              .RES_MASK(RES_MASK)) pe_u (
                    .clk, .resetn, .en(en),
                    .a0(a_rows[m][2*i+0]), .b0(b_pe[i][0]),
                    .a1(a_rows[m][2*i+1]), .b1(b_pe[i][1]),
                    .chainin(chain[i]),
                    .resulta(),
                    .chainout(chain[i+1])
                );
            end

            // One complete dot product emerges every cycle; just register it.
            always_ff @(posedge clk) begin
                if (!resetn)   c_out[m] <= '0;
                else if (en)   c_out[m] <= OUT_WIDTH'(chain[NUM_PE]);
            end
        end
    endgenerate

    // ---- valid: high once the pipeline has filled --------------------------
    logic [$clog2(LATENCY+1)-1:0] fill;
    always_ff @(posedge clk) begin
        if (!resetn)                    fill <= '0;
        else if (en && fill < LATENCY)  fill <= fill + 1'b1;
    end
    assign c_valid = (fill == LATENCY);

endmodule
