# TestScope

**TestScope** is an instrumented Python toolkit for fault-level evaluation of testability measures and automatic test-pattern generation (ATPG) search effort.

The project computes pin-level SCOAP and COP measures, performs equivalence fault collapsing, runs instrumented PODEM, simulates random patterns, and analyses per-fault search effort. It also includes verification scripts, benchmark circuits, datasets, result artefacts, a browser-based interface, and ModelSim testbenches.

## Research overview

The accompanying study asks whether SCOAP and COP predict the effort spent by a fixed, testability-neutral ATPG search, and whether composite indices improve that prediction. The reported evaluation covers 32,496 collapsed stuck-at faults from the ISCAS-85 circuits. The manuscript reports that the measures capture different aspects of difficulty and that the tested composites do not reliably outperform the better single measure.

Read `RESULTS.md` for the detailed results and limitations, `VERIFICATION.md` for the verification strategy, and `PREREGISTRATION.md` for the confirmatory protocol.

## Main capabilities

| Component | File | Purpose |
|---|---|---|
| Netlist parser and testability analysis | `testscope.py` | Parses `.bench` files and computes SCOAP, COP, and per-fault features |
| Fault collapsing | `collapse.py` | Performs structural equivalence fault collapsing |
| ATPG | `podem.py` | Instrumented PODEM with backtrack, decision, implication, and CPU-time counters |
| Fault simulation | `faultsim.py` | Pattern-parallel simulation and random-pattern detection counts |
| Dataset generation | `run_all.py` | Runs the flow and generates per-circuit and consolidated CSV datasets |
| Statistical analysis | `analyze.py` | Computes correlations, composite indices, bootstrap statistics, and hard-fault metrics |
| Heat-map generation | `heatmap.py` | Visualises testability and observed effort on circuit netlists |
| Browser interface | `testscope_app.py` | Runs the workflow through a local browser interface |
| Demonstration | `demo.py` | Runs a small end-to-end demonstration |

## Repository structure

```text
TestScope/
├── benchmarks/          # ISCAS-85 and small example .bench circuits
│   └── heldout/          # Additional held-out ISCAS-89-family netlists
├── data/                 # Earlier exploratory datasets
├── data_final/           # Final ISCAS-85 per-fault datasets
├── results*/             # Analysis outputs for the reported experiments
├── results_heldout/      # Held-out samples and summary
├── results_verification/ # Independent comparison outputs
├── heatmaps/             # Generated heat-maps and line-level data
├── modelsim/             # Verilog testbenches, ModelSim scripts and screenshots
├── examples/             # Small feature/fault-data examples
├── documentation/       # Technical notes and approved block diagram
│   └── figures/          # Approved TestScope block diagram (PNG/PDF)
├── datasets/             # Dataset guide and CSV data dictionary
└── *.py                  # TestScope implementation and verification scripts
```

The exploratory `data/` and final `data_final/` folders are both retained because they represent different experiment runs. Likewise, separate `results_*` folders are preserved rather than merged; consult each folder's `summary.txt` and the accompanying `RESULTS.md` to identify its experiment setting.

## Requirements

- Python 3.12 was used for the reported environment.
- Python packages listed in `requirements.txt`: NumPy, SciPy, pandas, scikit-learn, and Matplotlib.
- Optional tools for independent checks: Icarus Verilog and/or ModelSim. Atalanta is required only for the Atalanta comparison workflow.

## Installation

Clone the repository and enter its directory:

```bash
git clone https://github.com/Haris-Guhan/TestScope.git
cd TestScope
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Quick start

Run the included self-checks:

```bash
python validate_podem.py
python validate_faultsim.py
```

Run the ISCAS-85 dataset generation workflow (the benchmark files are included):

```bash
python run_all.py --iscas85 --heuristics first,scoap
```

Run the analysis:

```bash
python analyze.py
```

Generate heat-maps after analysis:

```bash
python heatmap.py c432 c880 --dot
```

Run the demonstration:

```bash
python demo.py
```

The commands above are the documented workflow. Runtime and generated output can vary with the environment and selected options.

## Browser interface

Linux/macOS:

```bash
./run_gui.sh
```

Windows:

```bat
run_gui.bat
```

Or, after installing the dependencies:

```bash
python testscope_app.py
```

The application runs locally. Open the local address printed in the terminal, upload or select a `.bench` netlist, configure the run, and inspect the resulting statistics, heat-map, and CSV output.

## Verification

The repository includes exhaustive-oracle checks, test-cube re-simulation, fault-simulator checks, Atalanta comparison support, and Verilog fault-injection re-verification.

```bash
python validate.py
python validate_podem.py
python validate_faultsim.py
```

For Verilog re-verification, install Icarus Verilog and see the options in:

```bash
python verilog_reverify.py --help
```

For Atalanta comparison, build/install Atalanta separately and consult:

```bash
python compare_atalanta.py --help
```

ModelSim testbenches and command scripts are in `modelsim/`; see `modelsim/README.txt`.

## Data and benchmark notes

- `data/` contains the earlier exploratory dataset.
- `data_final/` contains the final ISCAS-85 per-fault dataset identified in the project documentation.
- `datasets/README.md` describes where the actual datasets are stored; `datasets/DATA_DICTIONARY.md` summarises common CSV fields. The CSV data are kept in their canonical folders and are not duplicated under `datasets/`.
- `results_heldout/` contains sampled held-out results; corresponding additional netlists are in `benchmarks/heldout/`.
- Some benchmark circuits are third-party materials. Their original attribution and terms remain applicable; see the repository's benchmark provenance notes in `RESULTS.md` and `README` history where applicable.
- Do not interpret the held-out supplementary results as a full confirmatory study; the manuscript explains the protocol deviation and limitations.

## Documentation and architecture figure

- `documentation/README.md` explains the supporting documentation included in this repository.
- `documentation/figures/TestScope_Block_Diagram.png` is the approved TestScope architecture/block diagram used in this repository.
- `documentation/figures/TestScope_Block_Diagram.pdf` is a print-friendly version of the same diagram.
- `DEMO.md`, `RESULTS.md`, `VERIFICATION.md`, and `PREREGISTRATION.md` provide the project walkthrough, findings, verification approach, and confirmatory protocol.

The academic project report and presentation decks are intentionally kept outside this software repository. The editable PowerPoint source of the block diagram can be retained separately; the repository includes PNG and PDF viewing formats.

## Reproducibility and limitations

The main reported effort measurements depend on the ATPG implementation and search heuristic. The research conclusions should therefore be interpreted within the scope and limitations documented in `RESULTS.md` and the manuscript. The benchmark suite, experiment outputs, and verification artefacts are included to support inspection and reproduction.

## Licence and reuse

No licence file is included, in accordance with the project team's current instruction. The absence of a licence does not grant general permission to reuse or redistribute the project's code. Third-party benchmark files remain subject to their respective original terms.

## Acknowledgement

Developed as the TestScope project by the project authors at the School of Electrical and Electronics Engineering, SASTRA Deemed University. Refer to the project report/manuscript for the author list and institutional details.
