# TestScope confirmatory study: pre-registration (fill in, commit/timestamp BEFORE running `confirm`)

Date/time and commit hash of this file: [fill in]

## Status of the data
ISCAS-85 (c432 ... c7552) was used for development and exploratory analysis; its results informed this design.
The ISCAS-89 full-scan circuits below have NOT been run or analysed at the time of registration. [confirm]

## Primary hypothesis (H1)
A composite predictor fitted ONLY on ISCAS-85 (OLS on log(1 + backtracks) using the four features log(1+CC_act),
log(1+CO), -log2 P(activation), -log2 O; frozen in `frozen/backtracks.json`, SHA-256: [fill in]) has higher
hard-fault ROC-AUC than the better of SCOAP and COP on the ISCAS-89 circuits.

* Hard fault: >= 10 backtracks. A circuit counts only if it has >= 10 hard and >= 10 non-hard detected faults.
* Statistic: mean over qualifying circuits of AUC(OLS) - max(mean AUC(SCOAP), mean AUC(COP)).
* Test: two-level cluster bootstrap (circuits, then faults), B = 2000, seed 0. H1 is SUPPORTED if the share of
  resamples with delta > 0 is >= 0.95 (one-sided 5%). Otherwise H1 is NOT supported.
* Fallback (declared in advance): if fewer than 6 circuits qualify, the same test is run on the target
  "implications" (hard = top 10% within circuit, frozen/implications.json) and that becomes the primary test.

## Circuits (selected by design-family and size only, never by results)
One circuit per design family, to keep circuits independent: s298, s344, s382, s386, s420, s510, s641, s820, s953,
s1196, s1423, s1488, s5378, s9234. [VERIFY the family grouping against the ISCAS-89 documentation: believed
related pairs/groups are s344/s349, s382/s400/s444/s526, s420/s838, s641/s713, s820/s832, s1196/s1238, s1488/s1494.
Representative = the first listed.] Full-scan conversion: flip-flop outputs become inputs, flip-flop inputs outputs.
Time rule: a circuit that has not finished within [12] hours is dropped, and the drop is reported (not decided by results).

## Fixed settings
PODEM heuristic `first`, backtrack limit 10,000, 10,000 random patterns, seed 1, CPU time median of 3 runs,
detected-faults-only main subset, Wilcoxon/Holm tables as secondary analyses. Software versions: [fill in].

## Secondary analyses (labelled secondary)
Spearman rho and Kendall tau per circuit; decisions and implications targets with their own frozen models;
SCOAP-guided PODEM ablation (`--heuristic scoap`); sensitivity subsets (with redundant / aborted faults);
heat-maps of selected circuits.

## Deviations log
[Record every departure from this plan, with the reason and date.]


## Addendum (written 2026-10-22T06:06Z, BEFORE any held-out data were run): supplementary out-of-sample check
The small ISCAS-89 circuits listed above could not be obtained in the working environment, so the confirmatory run could NOT be
carried out as registered; that registration therefore remains unfulfilled. As a clearly labelled SUPPLEMENTARY and DESCRIPTIVE check
we use three larger full-scan ISCAS-89 circuits that were available (s9234tc, s13207tc, s15850tc; test-converted combinational
versions from the Atalanta distribution), with a seeded random sample of 3,000 collapsed faults each (seed 1), neutral PODEM,
backtrack limit 10,000. The model is frozen: results_final/composite_model.json (fitted on ISCAS-85 only), SHA-256 dd77339ef90e799376184efc27dfbc242e50f782d434741450d9c490b957c486.
Quantities reported: Spearman rho, hard-fault (>= 10 backtracks, detected faults) ROC-AUC, precision@k, capture@20% for SCOAP, COP,
RankBlend and OLS, and a bootstrap CI over faults for AUC(OLS) - max(AUC(SCOAP), AUC(COP)) per circuit. With three circuits no
significance test across circuits is possible; the result can only be described, not used to confirm H1.
