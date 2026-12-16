# TestScope Dataset Data Dictionary

The following field names are present in the consolidated per-fault datasets. Some columns differ between exploratory and final runs; consult the CSV header for the exact schema of each file.

## Per-fault dataset fields

| Field | Description |
|---|---|
| `circuit` | Benchmark circuit identifier. |
| `fault` | Fault identifier within the circuit. |
| `site` | Net or line where the fault is located. |
| `kind` | Fault category/type recorded by the dataset. |
| `stuck_at` | Stuck-at fault value (0 or 1). |
| `level` | Logic level/depth associated with the fault site. |
| `cc_act` | SCOAP activation controllability cost for activating the fault. |
| `co` | SCOAP observability cost. |
| `scoap_diff` | Combined SCOAP difficulty measure. |
| `c1` | COP probability that the line has logic value 1. |
| `o` | COP observation probability. |
| `dp` | COP detection probability. |
| `cop_diff` | COP-derived difficulty measure. |
| `status_first` | Outcome/status of the first PODEM run. |
| `backtracks_first` | PODEM backtracks under the first/neutral run. |
| `decisions_first` | PODEM decisions under the first/neutral run. |
| `implications_first` | PODEM implications under the first/neutral run. |
| `cpu_us_first` | CPU time in microseconds for the first/neutral run. |
| `status_scoap` | Outcome/status of the SCOAP-guided run (final dataset). |
| `backtracks_scoap` | Backtracks under the SCOAP-guided run. |
| `decisions_scoap` | Decisions under the SCOAP-guided run. |
| `implications_scoap` | Implications under the SCOAP-guided run. |
| `cpu_us_scoap` | CPU time in microseconds for the SCOAP-guided run. |
| `rp_count` | Number of random patterns detecting the fault, as recorded. |
| `rp_first` | Index/position of the first random pattern detecting the fault, as recorded. |
| `rp_dp` | Random-pattern detection probability/estimate. |
| `rp_patterns` | Number of random patterns used. |
| `verified` | Verification indicator for the recorded fault/test result. |

## Analysis output fields

| Field | Description |
|---|---|
| `rho` | Spearman rank correlation coefficient. |
| `tau` | Kendall rank correlation coefficient. |
| `auc` | Area under the ROC curve. |
| `n` / `n_hard` | Number of observations / hard faults used for a calculation. |
| `method` | Measure or analysis method being evaluated. |
| `prec@k` | Precision among the top-k ranked items, as defined by the analysis. |
| `capture@20%` | Fraction of hard faults captured in the top 20% ranking, as defined by the analysis. |

These descriptions are based on the column names and project documentation. Interpret units and exact operational definitions using `RESULTS.md`, the manuscript, and the generating scripts.
