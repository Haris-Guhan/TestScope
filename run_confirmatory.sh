#!/usr/bin/env bash
# Two-stage confirmatory workflow.  Usage:  ./run_confirmatory.sh freeze   |   ./run_confirmatory.sh confirm
#
#   freeze  : (re)build the ISCAS-85 dataset with the FINAL settings, fit the composite models, and freeze them
#             in frozen/*.json (prints SHA-256 hashes to record in PREREGISTRATION.md).
#   confirm : run the pre-registered ISCAS-89 circuits and evaluate the FROZEN models with NO refitting.
#
# Edit CIRCUITS89 only BEFORE the first confirm run, and record the list in PREREGISTRATION.md.
set -euo pipefail
LIMIT=${LIMIT:-10000}
PATTERNS=${PATTERNS:-10000}
BOOT=${BOOT:-2000}
VERIFY_FLAG=${VERIFY_FLAG:---no-verify}      # set VERIFY_FLAG="" to re-simulate every PODEM test cube (slow on big circuits)
CIRCUITS89="s298,s344,s382,s386,s420,s510,s641,s820,s953,s1196,s1423,s1488,s5378,s9234"   # one per design family (see PREREGISTRATION.md)
TARGETS="backtracks decisions implications"

case "${1:-}" in
freeze)
  python validate_podem.py && python validate_faultsim.py
  python run_all.py --iscas85 --heuristics first,scoap --limit "$LIMIT" --patterns "$PATTERNS" $VERIFY_FLAG --out-dir data_iscas85
  mkdir -p frozen
  for t in $TARGETS; do
    python analyze.py --data data_iscas85/all.csv --target "$t" --out "results_iscas85_$t" --boot 1000
    cp "results_iscas85_$t/composite_model.json" "frozen/$t.json"
  done
  echo; echo "Frozen models (record these hashes in PREREGISTRATION.md, then commit frozen/ BEFORE running 'confirm'):"
  sha256sum frozen/*.json
  ;;
confirm)
  [ -f frozen/backtracks.json ] || { echo "run './run_confirmatory.sh freeze' first"; exit 1; }
  python check_bench.py $(for c in ${CIRCUITS89//,/ }; do echo "benchmarks/$c.bench"; done)
  python run_all.py --circuits "$CIRCUITS89" --heuristics first,scoap --limit "$LIMIT" --patterns "$PATTERNS" --repeats 3 $VERIFY_FLAG --out-dir data_iscas89
  for t in $TARGETS; do
    python analyze.py --data data_iscas89/all.csv --target "$t" --frozen-model "frozen/$t.json" --out "confirm_$t" --boot "$BOOT"
  done
  echo; echo "PRIMARY RESULT: confirm_backtracks/summary.txt -> 'Cluster bootstrap' block, row 'OLS better-of' (P(d>0) >= 0.95 supports the hypothesis)."
  ;;
*) echo "usage: $0 freeze|confirm"; exit 1 ;;
esac
