# TestScope

**TestScope** is an instrumented Python toolkit for evaluating testability measures and automatic test-pattern generation (ATPG) search effort at the fault level.

The toolkit computes SCOAP and COP measures, performs structural equivalence fault collapsing, runs instrumented PODEM, simulates random test patterns, and analyses per-fault search effort. The repository also contains benchmark circuits, datasets, experimental results, verification scripts, ModelSim testbenches, and a local browser-based interface.

## Research overview

The project investigates whether SCOAP and COP testability measures predict the effort required by a fixed ATPG search, and whether composite indices improve that prediction.

The reported evaluation covers **32,496 collapsed stuck-at faults** from the ISCAS-85 benchmark circuits. The results and their limitations are documented in [`RESULTS.md`](RESULTS.md). The repository also includes verification information in [`VERIFICATION.md`](VERIFICATION.md) and the confirmatory protocol in [`PREREGISTRATION.md`](PREREGISTRATION.md).

## Main capabilities

| Component | File | Purpose |
|---|---|---|
| Netlist parsing and testability analysis | `testscope.py` | Parses BENCH netlists and computes SCOAP, COP, and fault-level features |
| Fault collapsing | `collapse.py` | Performs structural equivalence fault collapsing |
| ATPG | `podem.py` | Instrumented PODEM with search and effort counters |
| Fault simulation | `faultsim.py` | Simulates test patterns and records random-pattern detection information |
| Dataset generation | `run_all.py` | Runs the analysis flow and generates per-circuit and consolidated CSV datasets |
| Statistical analysis | `analyze.py` | Computes correlations, composite indices, and hard-fault metrics |
| Heat-map generation | `heatmap.py` | Generates visualisations of testability and observed effort |
| Browser interface | `testscope_app.py` | Provides a local browser-based interface |
| Demonstration | `demo.py` | Runs a small end-to-end demonstration |
| Benchmark checks | `check_bench.py` | Checks benchmark netlist properties |
| Verification | `validate.py`, `validate_podem.py`, `validate_faultsim.py` | Runs implementation and simulation checks |
| Independent comparisons | `compare_atalanta.py`, `verilog_reverify.py` | Supports Atalanta comparison and Verilog re-verification |

## Repository structure

```text
TestScope/
├── benchmarks/              # ISCAS and small example BENCH circuits
│   └── heldout/              # Additional held-out benchmark netlists
├── data/                     # Earlier exploratory datasets
├── data_final/               # Final per-fault datasets
├── datasets/                 # Dataset guide and data dictionary
├── documentation/            # Documentation and approved block diagram
│   ├── README.md
│   ├── TestScope_Block_Diagram.png
│   └── TestScope_Block_Diagram.pdf
├── modelsim/                 # Verilog testbenches and ModelSim scripts
├── results/                  # Experimental results
├── results_decisions/        # Decision-model results
├── results_final/            # Final analysis outputs
├── results_final_impl/       # Implementation-related final outputs
├── results_final_scoap/      # SCOAP-related final outputs
├── results_heldout/          # Held-out evaluation outputs
├── results_implications/     # Additional analysis outputs
├── results_verification/     # Independent verification outputs
├── analyze.py
├── check_bench.py
├── collapse.py
├── compare_atalanta.py
├── demo.py
├── faultsim.py
├── heatmap.py
├── heldout_check.py
├── podem.py
├── run_all.py
├── testscope.py
├── testscope_app.py
├── validate.py
├── validate_faultsim.py
├── validate_podem.py
├── verilog_reverify.py
├── requirements.txt
├── DEMO.md
├── RESULTS.md
├── VERIFICATION.md
└── PREREGISTRATION.md
```

The exploratory `data/` and final `data_final/` directories are kept separate because they represent different experiment runs. The result directories are also retained separately; do not merge them without checking the experiment settings and summaries.

## Requirements

- Python 3.12 was used for the reported environment.
- Python dependencies are listed in `requirements.txt`: NumPy, SciPy, pandas, scikit-learn, and Matplotlib.
- Optional tools for independent checks include Icarus Verilog and/or ModelSim. Atalanta is needed only for the Atalanta comparison workflow.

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

**Linux/macOS**

```bash
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

Install the Python dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Quick start

Run the PODEM and fault-simulator validation scripts:

```bash
python validate_podem.py
python validate_faultsim.py
```

Generate the ISCAS-85 datasets:

```bash
python run_all.py --iscas85 --heuristics first,scoap
```

The script supports additional options. To inspect them:

```bash
python run_all.py --help
```

Run the statistical analysis:

```bash
python analyze.py
```

Generate heat-maps for selected circuits:

```bash
python heatmap.py c432 c880 --dot
```

Run the demonstration:

```bash
python demo.py
```

Generated files and execution time depend on the selected options and the execution environment. Review the script help and the relevant result summaries before running a full experiment.

## Browser interface

The application can be launched locally.

**Linux/macOS**

```bash
./run_gui.sh
```

**Windows**

```bat
run_gui.bat
```

Alternatively, after installing the dependencies:

```bash
python testscope_app.py
```

Open the local address printed in the terminal. The interface allows a user to select or provide a BENCH netlist, configure a run, and inspect the generated statistics and outputs.

## Verification

The repository contains validation scripts, benchmark checks, Verilog re-verification support, and ModelSim testbenches.

Run the main validation scripts:

```bash
python validate.py
python validate_podem.py
python validate_faultsim.py
```

Check the benchmark utility options:

```bash
python check_bench.py --help
```

For Verilog re-verification, install Icarus Verilog and inspect the available options:

```bash
python verilog_reverify.py --help
```

For the Atalanta comparison workflow, install/build Atalanta separately and inspect:

```bash
python compare_atalanta.py --help
```

ModelSim testbenches and command scripts are in `modelsim/`. See [`modelsim/README.txt`](modelsim/README.txt) for usage notes.

## Data and benchmark notes

- `data/` contains earlier exploratory per-fault datasets.
- `data_final/` contains the final per-fault datasets used for the reported analysis.
- `datasets/README.md` describes the dataset locations.
- `datasets/DATA_DICTIONARY.md` describes commonly used CSV fields. The data are kept in their canonical directories and are not duplicated inside `datasets/`.
- `benchmarks/` contains the BENCH netlists used by the toolkit, including the held-out subdirectory.
- The `results_*` directories contain outputs from different experiment configurations. Consult the relevant summaries and [`RESULTS.md`](RESULTS.md) before comparing results across directories.

Some benchmark files may be third-party materials. Their original attribution and terms continue to apply.

## Documentation and block diagram

- [`documentation/README.md`](documentation/README.md) provides an overview of the supporting documentation.
- [`documentation/TestScope_Block_Diagram.png`](documentation/TestScope_Block_Diagram.png) is the approved TestScope block diagram.
- [`documentation/TestScope_Block_Diagram.pdf`](documentation/TestScope_Block_Diagram.pdf) is the printable version of the same diagram.
- [`DEMO.md`](DEMO.md) provides the demonstration walkthrough.
- [`RESULTS.md`](RESULTS.md) describes the experimental findings and limitations.
- [`VERIFICATION.md`](VERIFICATION.md) describes the verification approach.
- [`PREREGISTRATION.md`](PREREGISTRATION.md) records the confirmatory protocol.

The academic project report and presentation decks are intentionally kept outside this software repository.

## Reproducibility and limitations

The reported ATPG effort measurements depend on the implementation and search heuristic. Interpret the findings within the scope and limitations described in `RESULTS.md` and the associated research documentation. The benchmark circuits, datasets, result artefacts, and verification scripts are provided to support inspection and reproduction of the documented workflows.

## Licence and reuse

No licence file is included, in accordance with the project team's current instructions. The absence of a licence does not grant general permission to use, modify, or redistribute the project's code. Third-party benchmark materials remain subject to their respective original terms.

## Acknowledgement

TestScope was developed as a project at the School of Electrical and Electronics Engineering, SASTRA Deemed University. Refer to the separate academic project report for the project authors and institutional details.
