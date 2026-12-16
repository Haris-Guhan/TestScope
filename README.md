# TestScope Datasets

The actual CSV datasets are already stored in the repository's canonical folders. They are intentionally not copied here again, to avoid duplicate files and uncertainty about which copy is authoritative.

## Dataset locations

| Repository path | Contents |
|---|---|
| `data/` | Earlier exploratory per-circuit and consolidated ISCAS-85 fault datasets. |
| `data_final/` | Final per-circuit and consolidated ISCAS-85 fault datasets used for the reported analysis. |
| `examples/` | Small illustrative feature/fault CSVs for the full adder, c17, and c432 examples. |
| `results/`, `results_decisions/`, `results_final/`, `results_final_impl/`, `results_final_scoap/`, `results_implications/` | Experiment-specific statistical summaries and model outputs. |
| `results_heldout/` | Held-out circuit sample datasets and summary. |
| `results_verification/` | Independent Atalanta comparison output. |
| `heatmaps/` | Line-level SCOAP/observability values used for heat-map visualisation. |

See `DATA_DICTIONARY.md` for the main CSV fields.
