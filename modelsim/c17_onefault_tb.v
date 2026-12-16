module good_ckt(input [4:0] pi, output [1:0] po);
  wire n_1 = pi[0];
  wire n_2 = pi[1];
  wire n_3 = pi[2];
  wire n_6 = pi[3];
  wire n_7 = pi[4];
  wire n_10_r; nand (n_10_r, n_1, n_3);
  wire n_10 = n_10_r;
  wire n_11_r; nand (n_11_r, n_3, n_6);
  wire n_11 = n_11_r;
  wire n_16_r; nand (n_16_r, n_2, n_11);
  wire n_16 = n_16_r;
  wire n_19_r; nand (n_19_r, n_11, n_7);
  wire n_19 = n_19_r;
  wire n_22_r; nand (n_22_r, n_10, n_16);
  wire n_22 = n_22_r;
  wire n_23_r; nand (n_23_r, n_16, n_19);
  wire n_23 = n_23_r;
  assign po[0] = n_22;
  assign po[1] = n_23;
endmodule
module flt0(input [4:0] pi, output [1:0] po);
  wire n_1 = pi[0];
  wire n_2 = pi[1];
  wire n_3 = pi[2];
  wire n_6 = pi[3];
  wire n_7 = pi[4];
  wire n_10_r; nand (n_10_r, n_1, n_3);
  wire n_10 = n_10_r;
  wire n_11_r; nand (n_11_r, n_3, n_6);
  wire n_11 = 1'b1;
  wire n_16_r; nand (n_16_r, n_2, n_11);
  wire n_16 = n_16_r;
  wire n_19_r; nand (n_19_r, n_11, n_7);
  wire n_19 = n_19_r;
  wire n_22_r; nand (n_22_r, n_10, n_16);
  wire n_22 = n_22_r;
  wire n_23_r; nand (n_23_r, n_16, n_19);
  wire n_23 = n_23_r;
  assign po[0] = n_22;
  assign po[1] = n_23;
endmodule
module tb;
  reg [4:0] pi; wire [1:0] g;
  good_ckt gd(pi, g);
  wire [1:0] f0; flt0 u0(pi, f0);
  initial begin
    // fault 0: 11/sa1
    pi = 5'b11110; #10; if (g !== f0) $display("DET  0 11/sa1"); else $display("MISS 0 11/sa1");
    pi = 5'b11111; #10; if (g !== f0) $display("DET  0 11/sa1"); else $display("MISS 0 11/sa1");
    pi = 5'b11110; #10; if (g !== f0) $display("DET  0 11/sa1"); else $display("MISS 0 11/sa1");
    $finish;
  end
endmodule