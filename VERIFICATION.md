# Verification report (Verification lead items)

Tools: Atalanta 2.0 (FAN-based ATPG with built-in HOPE option; built from github.com/hsluoyz/Atalanta), Icarus Verilog 12
(open-source simulator used for the large sampled testbenches; the generated Verilog is plain Verilog-2001). ModelSim Intel FPGA
Starter Edition 2020.1 was run by the team on the c17 testbenches. HOPE was used through Atalanta's `-H` option; the standalone "Fault" tool was not attempted.
Atalanta settings: `-b 10000 -r 0 -N -s 1 -v` (deterministic phase only, no compaction), same limit as our PODEM (10,000).
Reproduce: `python compare_atalanta.py --atalanta <path> --hope` and `python verilog_reverify.py --circuits c432,c499,c880,c1355,c1908`.

## 1. Comparison with Atalanta (all ten ISCAS-85 circuits; `results_verification/atalanta_comparison.csv`)
| Circuit | Collapsed faults (ours / Atalanta) | Redundant + aborted, ours | Redundant + aborted, Atalanta | Coverage %, ours | Coverage %, Atalanta |
|---|---|---|---|---|---|
| c432 | 524 / 524 | 6 | 4 | 98.855 | 99.237 |
| c499 | 758 / 758 | 8 | 8 | 98.945 | 98.945 |
| c880 | 942 / 942 | 0 | 0 | 100.000 | 100.000 |
| c1355 | 1574 / 1574 | 48 | 8 | 96.950 | 99.492 |
| c1908 | 1879 / 1879 | 16 | 9 | 99.148 | 99.521 |
| c2670 | 2747 / 2747 | 117 | 117 | 95.741 | 95.741 |
| c3540 | 3428 / 3428 | 207 | 137 | 93.961 | 96.004 |
| c5315 | 5350 / 5350 | 59 | 59 | 98.897 | 98.897 |
| c6288 | 7744 / 7744 | 48 | 46 | 99.380 | 99.406 |
| c7552 | 7550 / 7550 | 172 | 139 | 97.722 | 98.159 |

* **Fault lists are identical in size on all ten circuits**: our equivalence collapsing agrees with Atalanta's.
* **Atalanta's own test vectors, re-simulated in our fault simulator on our fault list, reproduce Atalanta's reported coverage
  exactly (to 3 decimals) on all ten circuits**: same fault model and detection semantics.
* **Soundness:** no fault that our PODEM labels redundant is detected by Atalanta's vectors (0 contradictions, all ten circuits).
* **HOPE mode** (`-H`) coverage equals the default fault-simulator coverage on 8 of 10 circuits and differs by at most 0.06 percentage
  points on c6288 and c7552 (different pattern sets).
* **Where we differ:** our plain PODEM leaves more faults unresolved (redundant or aborted at the limit) on 6 circuits and the same
  number on 4, so our coverage is never higher than Atalanta's. Atalanta's FAN techniques (unique sensitization, multiple backtrace)
  resolve most of the faults our PODEM aborts (e.g. c1355: 48 vs 8; c3540: 207 vs 137). Backtrack totals are not comparable across
  the two tools (different search and counting), but they show the effort numbers in our study are specific to plain PODEM.

## 2. Gate-level fault injection in Verilog (`verilog_reverify.py`)
For 100 randomly sampled faults per circuit (c432, c499, c880, c1355, c1908) plus all faults of c17, the full adder and s27, the netlist
is exported as structural Verilog with the fault physically injected (stem tied to a constant, or one gate pin for a fanout branch). Our
PODEM vector, with don't-cares filled with 0, 1 and random values, is applied to the good and faulted designs.
**578 of 578 faults were exposed at the outputs under all three fillings** (500 on the benchmarks, 78 on the small circuits).
Negative control: random vectors on c17 and s27 expose only 18 of 52 faults, so the check can fail.


## 3. ModelSim (run by the team)
Screenshots in `modelsim/screenshots/`: `modelsim_wave_c17_onefault.png` (fault 11/sa1: pi = 11110, 11111, 11110; fault-free g = 00, 01, 00;
faulty f0 = 11; the transcript prints DET three times) and `modelsim_batch_c17.png` (batch run over all 22 collapsed c17 faults; simulation
ends at 66 ps; the visible transcript lines report DET for faults 19, 20 and 21). The larger sampled testbenches were simulated with Icarus Verilog only.
