// Array-level check + activity capture for the free-running arrays (M=K=16).
// Same workload as the VCD matrix: seed 1, one alpha prologue, 400 columns.
// Verifies EVERY output against expected values, including MARLIN builds
// (expected values from MARLIN's exhaustive lookup table).
`timescale 1ns/1ps
module array_tb;
  parameter int BASE=0, MODE=0, KIND=0, LEVEL=0, D=0, E=0, XI=0;
  localparam int M=16,K=16,N=400,NPE=BASE?K/2:K/4;
  logic clk=0; always #2 clk=~clk;                       // 4 ns
  logic resetn=0,en=0,col0=0,ce=0,cl=0; logic [3:0] ar=0;
  logic [M*K*8-1:0] a=0; logic [K*8-1:0] b=0; logic [K*9-1:0] y=0;
  logic [M*28-1:0] c; logic v;
  logic [M*K*8-1:0] am[0:0]; logic [K*8-1:0] bm[0:N-1]; logic [K*9-1:0] ym[0:N-1];
  logic [M*28-1:0] xm[0:N-1];
  generate if (BASE) begin : g
    baseline_array_ff #(.M(M),.K(K),.MULT_KIND(KIND),.MARLIN_LEVEL(LEVEL)) dut
      (.clk,.resetn,.en,.a_rows(a),.b_row(b),.c_out(c),.c_valid(v));
  end else begin : g
    systolic_array_ff #(.MODE(MODE),.M(M),.K(K),.MULT_KIND(KIND),.MARLIN_LEVEL(LEVEL),
      .PREADD_APPROX_BITS(D),.CORR_APPROX_BITS(E),.XI_APPROX_BITS(XI)) dut
      (.clk,.resetn,.en,.a_rows(a),.b_row(b),.y_row(y),.col0,.alpha_row(ar),
       .alpha_calc_en(ce),.alpha_calc_load(cl),.c_out(c),.c_valid(v));
  end endgenerate
  string sd,vf,xf; int got=0,bad=0;
  always @(posedge clk) if (v && en && got<N) begin
    for (int m=0;m<M;m++) if (c[m*28+:28]!==xm[got][m*28+:28]) begin
      bad++; if (bad<5) $display("MISMATCH col %0d row %0d got %0d exp %0d",got,m,$signed(c[m*28+:28]),$signed(xm[got][m*28+:28])); end
    got++; end
  task tick(int n=1); repeat(n) @(posedge clk); #0.1; endtask
  initial begin
    void'($value$plusargs("stim=%s",sd)); void'($value$plusargs("exp=%s",xf));
    $readmemh({sd,"/a.hex"},am); $readmemh({sd,"/b.hex"},bm); $readmemh({sd,"/y.hex"},ym); $readmemh(xf,xm);
    if ($value$plusargs("vcd=%s",vf)) begin $dumpfile(vf); $dumpvars(0,g.dut); end
    tick(3); resetn=1; tick(); a=am[0];
    if (!BASE) for (int m=0;m<M;m++) begin ar=m; ce=1; tick(K/4); ce=0; cl=1; tick(); cl=0; end
    $display("STREAM_START_PS %0d",$rtoi($realtime*1000)); en=1;
    for (int n=0;n<N;n++) begin col0=(n==0); b=bm[n]; y=ym[n]; tick(); end
    col0=0; tick(14);
    $display("RESULT %s checked=%0d mismatches=%0d",(got==N&&bad==0)?"PASS":"FAIL",got*M,bad); $finish;
  end
endmodule
