Run in ModelSim (or Questa); plain Verilog-2001, no vendor features.
 1. Open ModelSim, then in the Transcript:   cd <path to this modelsim folder>
 2. Batch regression:      set ckt c17 ; do batch.do          (also: fulladder, s27, c432)
    Command line instead:  vsim -c -do "set ckt c17; do batch.do"
 3. Waveform demo:         do wave_demo.do                    (fault 11/sa1 injected into c17)
Expected console output for batch.do: one line "DET  <k> <fault>" per fault per test vector, and NO line starting with MISS.
  c17: 66 DET lines (22 faults x 3 vectors)   fulladder: 78   s27: 90   c432: 120 (40 faults x 3)   c17_onefault: 3
Every fault is applied with 3 different fillings of the vector's don't-care bits; DET means the faulty design's outputs differ from the
fault-free design's, i.e. the PODEM test really detects the fault in gate-level simulation. A MISS line would mean it does not.
The faulted designs are modules flt0, flt1, ... (a stem fault ties a net to a constant, a branch fault ties one gate input); good_ckt is the original netlist.
Regenerate files:  python verilog_reverify.py --circuits c432 --faults 40 --out modelsim --keep-files
