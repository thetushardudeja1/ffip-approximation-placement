// Final output register for one C[m,n] result. Separated from
// correction_unit.sv so that the "accumulator" C1 error-injection site
// (code/golden_model/error_injection.py's 'accumulator' site, modelling
// e.g. output-register/quantization error after correction has already been
// applied) maps onto a distinct, identifiable RTL stage rather than being
// folded into correction_unit's own register.
//
// clear resets the stored value (start of a new output tile); load latches
// a new corrected result in.
module accumulator #(
    parameter int WIDTH = 28
) (
    input logic clk,
    input logic resetn,
    input logic clear,
    input logic load,

    input  logic signed [WIDTH-1:0] c_in,
    output logic signed [WIDTH-1:0] c_out
);

    always_ff @(posedge clk) begin
        if (!resetn || clear) c_out <= '0;
        else if (load) c_out <= c_in;
    end

endmodule
