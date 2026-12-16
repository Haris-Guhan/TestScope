# TestScope Datasets

The CSV datasets and experiment outputs are stored in the repository's data and results directories. They are intentionally not duplicated in this folder. This directory contains documentation to help identify the purpose of those files.

## Dataset locations

| Repository path | Contents |
|---|---|
| `data/` | Earlier exploratory per-circuit and consolidated ISCAS-85 fault datasets. |
| `data_final/` | Final per-circuit and consolidated datasets used for the reported analysis. |

## Experimental result locations

| Repository path | Contents |
|---|---|
| `results/` | General experimental summaries, metrics, and plots. |
| `results_decisions/` | Decision-oriented analysis outputs. |
| `results_final/` | Final analysis outputs. |
| `results_final_impl/` | Implementation-related final outputs. |
| `results_final_scoap/` | SCOAP-related final outputs. |
| `results_heldout/` | Held-out circuit evaluation samples and summary. |
| `results_implications/` | Additional analysis and implication outputs. |
| `results_verification/` | Independent verification/comparison outputs. |

The directories are kept separate because they represent different experiment configurations or evaluation purposes. Do not combine their contents without checking the associated experiment settings and summaries.

## Data dictionary

See [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md) for descriptions of the principal CSV fields and metrics.

The benchmark netlists used by the toolkit are stored separately in `../benchmarks/`. The ModelSim testbenches and scripts are stored in `../modelsim/`.
