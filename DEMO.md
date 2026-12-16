# Demo run-of-show (about 10 minutes, five presenters)

## Before the demo (do this the day before, on the demo laptop)
1. `./run_gui.sh` once (Windows: `run_gui.bat`) so the environment is installed; close it.
2. `python demo.py` once; confirm `demo_output/c432_heatmap.png` appears. Keep `demo_output/` as the backup if anything fails live.
3. Open ModelSim, `cd` to the `modelsim` folder, run `set ckt c17 ; do batch.do` once to check it works.
4. Have these ready in tabs: `RESULTS.md`, `results_final/rho_by_circuit.png`, `results_verification/atalanta_comparison.csv`, the slides.
Never run c3540, c6288 or c7552 live (20+ minutes each); show their pre-computed rows in `data_final/`.

## Run-of-show
| Min | Presenter (role) | What to show | Command / file |
|---|---|---|---|
| 0-1 | Research lead | Problem, three research questions, honest headline (negative composite result) | slides 2 and 6 |
| 1-3 | Algorithm lead | c17 by hand: SCOAP/COP table, one fault, PODEM vector, good vs faulty outputs. Check one number on the board: line 10 = NAND(1,3) so CC0 = 1+1+1 = 3 and CC1 = min(1,1)+1 = 2 | `python demo.py` (part 1) |
| 3-4 | Netlist & data lead | Benchmarks match published sizes and fault counts; the per-fault CSV columns | `python check_bench.py benchmarks/c432.bench`, `data_final/c432.csv` |
| 4-6 | GUI & integration lead | Browser GUI: choose c432, limit 300, Run; statistics, rank correlations, heat-map, hardest faults, CSV download | `./run_gui.sh` |
| 6-8 | Verification lead | ModelSim: waveform with one injected fault (outputs differ), then batch run (all DET, no MISS); Atalanta table | `do wave_demo.do`, `set ckt c17 ; do batch.do`, `atalanta_comparison.csv` |
| 8-10 | Research lead | Results and conclusion; limitations; next steps | slides 6 and 8 |

## Likely questions
- **Why no composite win?** Most faults need zero backtracks (66-99%), the tests across circuits are underpowered, and a held-out check did not reproduce the ISCAS-85 gain.
- **Why not the small ISCAS-89 circuits?** The netlists were not available to us; the pre-registered run is listed as future work.
- **Is it correct?** Exhaustive-simulation oracles, identical fault counts and coverage cross-checks with Atalanta, and gate-level Verilog fault injection.
- **Patent?** A preliminary search found close prior work (Roy and Agrawal, VLSID 2024); we are not claiming one.
