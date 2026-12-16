# TestScope: first real-benchmark results (ISCAS-85, all ten circuits)

Setup: collapsed stuck-at faults, PODEM with testability-neutral backtrace (`first`), backtrack limit 2000,
10,000 random patterns, leave-one-benchmark-out (LOBO) for fitted predictors, detected faults only.
Commands: `python run_all.py --circuits <10 circuits> --heuristics first --limit 2000 --no-verify`, then
`python analyze.py [--target decisions|implications]`.  Outputs: `data/`, `results/` (backtracks),
`results_decisions/`, `results_implications/`, `heatmaps/`.

## Sanity checks passed
* Circuit sizes match the published ISCAS-85 table (PI / PO / gates) for all ten.
* Collapsed fault counts: 524, 758, 942, 1574, 1879, 2747, 3428, 5350, 7744, 7550 (c432 ... c7552).
* 32,496 faults: 31,759 detected, 289 proven redundant, 448 aborted at the limit (1.4%).
* No fault detected by random simulation was ever labelled redundant by PODEM.
* NOTE: PODEM test-cube re-simulation was switched OFF (`--no-verify`) for speed in these runs; it was
  validated on toy and 40 random circuits only. Re-run small circuits without `--no-verify` before publishing.

## Headline: mean Spearman rho over the 10 circuits
| target | SCOAP | COP | RankAvg | RankBlend | OLS | GBM |
|---|---|---|---|---|---|---|
| backtracks (research hook) | 0.110 | 0.139 | 0.137 | 0.130 | 0.094 | 0.103 |
| decisions | 0.549 | 0.437 | 0.524 | 0.540 | 0.537 | - |
| implications | 0.491 | 0.404 | 0.471 | 0.480 | 0.513 | - |

* Backtracks are ZERO for 66-99% of detected faults, so rank correlation on them is weak for every predictor.
* On backtracks the composite does NOT significantly beat the best single measure
  (RankBlend vs SCOAP p = 0.56, vs COP p = 0.43, Wilcoxon n = 10; wins on 4/10 circuits).
* On decisions the fitted blend weight collapses to SCOAP (alpha* = 1.0 in 9 of 10 folds): no gain from COP.
* Exploratory (not LOBO): COP tracks random-pattern detection counts far better (mean rho 0.86) than SCOAP (0.48).
  SCOAP is the better predictor of deterministic effort, COP of random-pattern resistance.

## Hard-fault classification (the patent angle)
| target / definition | metric | SCOAP | COP | RankBlend | OLS |
|---|---|---|---|---|---|
| backtracks >= 10 (7 circuits qualify) | ROC-AUC | 0.677 | 0.616 | 0.641 | **0.771** |
| | precision@k | 0.043 | 0.003 | 0.012 | **0.175** |
| | capture@20% | 0.350 | 0.316 | 0.387 | **0.566** |
| top 10% implications (10 circuits) | ROC-AUC | 0.663 | 0.657 | 0.663 | **0.697** |
| top 10% decisions (10 circuits) | ROC-AUC | 0.688 | 0.706 | 0.685 | 0.701 |

The fitted multi-feature (OLS) composite has the best point estimates here, but see the significance tests
below: the gain is not statistically significant, GBM did not reproduce it, and only 7 circuits qualify
for the backtracks task. Treat it as a lead, not a result.

## Caveats
* Aborted faults (the hardest ones) are excluded from the default subset. Counting them at the limit raises
  rho (backtracks: SCOAP 0.132, COP 0.164, RankBlend 0.160). Re-run with a larger `--limit` (10000).
* Backtrack counts depend on the PODEM implementation (backtrace heuristic, X-path check, tie-breaking).
* The SCOAP-guided ablation (`--heuristics first,scoap`) has not been run on the real circuits yet.
* CPU times are single-run, not repeated medians.

## Significance tests (added to analyze.py)
Every fitted method is compared with SCOAP, COP and BestSingle(LOO) (SCOAP or COP, chosen using the *other*
circuits only, so the baseline is not cherry-picked per circuit). Wilcoxon signed-rank across circuits, Holm
correction over all 12 comparisons per table; AUC comparisons also get a two-level cluster bootstrap
(circuits, then faults). Full tables: `results*/summary.txt`.

* **No fitted composite beats the best single measure on any target after Holm correction**
  (smallest corrected p = 0.17 over all three targets; most are 1.0).
* The only uncorrected p < 0.05 results are composite-vs-COP on decisions and implications. COP is the
  weaker baseline there and every composite contains SCOAP, so this is not evidence that combining helps.
* Spearman rho, backtracks: OLS vs BestSingle(LOO) -0.045 (3/10 circuits better, p = 0.28).
* Hard-fault AUC, backtracks (n = 7): OLS vs SCOAP +0.094, better in 5/7, Wilcoxon p = 0.109 (Holm 1.0);
  cluster bootstrap 95% CI [-0.004, +0.191], P(delta > 0) = 0.97.
* Hard-fault AUC, implications (n = 10): OLS vs SCOAP +0.034, better in 8/10, p = 0.084; bootstrap 95% CI
  [-0.001, +0.064], P(delta > 0) = 0.97. Against the conservative better-of(SCOAP, COP): +0.020, CI [-0.033, +0.057].
* The OLS hard-fault gain points the same way on two different targets, but its CIs include zero. More
  circuits (ISCAS-89 full-scan, ITC'99 cores) would be needed to settle it: with n = 10 the smallest possible
  Wilcoxon p is 0.002 before correction, and 12 comparisons make Holm very conservative.

## Update: final settings (backtrack limit 10,000) and the candidate composites
Data: `data_final/` (all ten ISCAS-85 circuits, 32,496 collapsed faults). With the neutral `first` heuristic:
31,815 detected, 320 proven redundant, 361 aborted (was 448 aborted at limit 2,000). Analysis outputs:
`results_final/` (backtracks, neutral PODEM), `results_final_scoap/` (SCOAP-guided PODEM ablation),
`results_final_impl/` (implications). The nine composites were fixed before this run and all are reported.
Test-cube verification was still OFF for these runs.

| predictor | rho, neutral PODEM | AUC, neutral | rho, SCOAP-guided PODEM | AUC, SCOAP-guided | rho, implications |
|---|---|---|---|---|---|
| SCOAP | 0.118 | 0.680 | 0.167 | 0.692 | 0.495 |
| COP | 0.143 | 0.613 | 0.224 | 0.695 | 0.406 |
| HybridAO | **0.151** | 0.714 | **0.241** | **0.833** | 0.409 |
| HybridOA | 0.092 | 0.542 | 0.043 | 0.500 | 0.439 |
| GeoRank | 0.146 | 0.668 | 0.221 | 0.720 | 0.478 |
| OLS | 0.089 | 0.785 | 0.218 | 0.811 | **0.516** |
| Logit | 0.093 | **0.792** | 0.233 | 0.819 | 0.497 |

(AUC = hard-fault ROC-AUC over the 7 circuits with enough hard faults for the backtracks target; rho is the mean
Spearman over 10 circuits; GBM omitted from the ablation columns.)

* Raising the limit from 2,000 to 10,000 changed little (e.g. SCOAP 0.110 -> 0.118, OLS AUC 0.771 -> 0.785).
* **Circularity check:** with SCOAP-guided PODEM the correlation of SCOAP rises (0.118 -> 0.167) but COP's rises
  more (0.143 -> 0.224), so the SCOAP result is not simply an artefact of guidance. SCOAP guidance also leaves
  more faults aborted (490 vs 361).
* **HybridAO** (SCOAP activation + COP observability) is the best rank-correlation composite and the strongest
  non-regression hard-fault classifier; its mirror image **HybridOA** is the worst predictor in every setting.
  This suggests COP's observability and SCOAP's activation cost carry complementary information, whereas
  COP's activation probability adds little. This is a hypothesis from one of nine candidates, not a result.
* OLS and Logit lead hard-fault classification on backtracks (AUC about 0.79) but trail on rank correlation.
* **No composite is significant after Holm correction** (smallest corrected p = 0.225 for rho, 0.375 for AUC).
  This is partly structural: with 7 circuits the smallest possible Wilcoxon p is 0.0156, and 24 to 27 comparisons
  multiply it by up to 24, so even 7/7 wins (HybridAO, GeoRank, RankAvg under SCOAP-guided PODEM) cannot pass.
  With ten circuits and a single pre-specified test the situation is much better; this is the case for the
  confirmatory run.
* Still exploratory: same ISCAS-85 data that shaped the design. The confirmatory pre-registration should name
  ONE primary predictor (it currently names OLS) and keep HybridAO / Logit as secondary.

## Held-out check and conclusion
The small ISCAS-89 circuits of the pre-registration could not be obtained, so the registered confirmatory run was NOT carried out
(see the addendum in PREREGISTRATION.md, written with the frozen model's SHA-256 before the data were run). As a supplementary,
descriptive check the frozen ISCAS-85 model (`results_final/composite_model.json`, never refitted) was applied to three larger full-scan
ISCAS-89 circuits (3,000 sampled collapsed faults each, neutral PODEM, limit 10,000). Files: `results_heldout/`, `heldout_check.py`.

| circuit | gates | hard faults | rho SCOAP / COP / OLS | AUC SCOAP / COP / RankBlend / OLS | AUC(OLS) - better single (95% CI) |
|---|---|---|---|---|---|
| s9234tc | 5,825 | 216 | 0.418 / 0.391 / 0.406 | 0.897 / 0.889 / 0.903 / 0.891 | -0.007 [-0.021, +0.008] |
| s13207tc | 8,620 | 9 | 0.278 / 0.221 / 0.227 | not computed (< 10 hard faults) | n/a |
| s15850tc | 10,369 | 22 | 0.424 / 0.342 / 0.339 | 0.720 / 0.635 / 0.683 / 0.694 | -0.031 [-0.147, +0.063] |

**Conclusion.**
1. SCOAP and COP are informative but only moderate predictors of PODEM effort: weak on ISCAS-85 backtracks (mean rho 0.12 to 0.14,
   zero-inflated), stronger on continuous effort measures (implications rho 0.50 / 0.41) and on larger circuits (rho up to about 0.42).
2. Each measure captures a different notion of difficulty: SCOAP tracks deterministic effort (best rank predictor on all three
   held-out circuits), COP tracks random-pattern detectability (rho about 0.86 with random detection counts).
3. No composite significantly beat the best single measure on ISCAS-85 after correction, and the one promising signal (fitted OLS / Logit
   hard-fault AUC about 0.79 vs 0.68 for SCOAP) did not reproduce on the two held-out circuits where AUC could be computed (differences
   -0.007 and -0.031). The research hook (a composite that correlates better than either measure alone) is therefore NOT supported.
4. The paper should be a characterisation study with a negative result on composites; the patent angle is weak (see the prior-art notes).
Still open: the registered confirmatory run on small ISCAS-89 circuits, ModelSim re-run of the generated Verilog, the "Fault" tool
comparison, a full literature review and a professional prior-art search.
