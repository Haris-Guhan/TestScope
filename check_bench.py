"""
check_bench.py -- sanity-check netlists before a run: parse, full-scan conversion, sizes.
Compare the printed PI / PO / DFF / gate counts with the benchmark distribution's own table
(e.g. the ISCAS-89 README/LIST) before trusting a file.

Usage: python check_bench.py benchmarks/s298.bench benchmarks/s344.bench ...
"""
import re, sys
from testscope import parse_bench

def main(paths):
    print(f"{'circuit':<10}{'PI':>5}{'PO':>5}{'DFF':>6}{'gates':>7}{'scanPI':>8}{'scanPO':>8}{'depth':>7}")
    for p in paths:
        txt = open(p).read()
        dff = len(re.findall(r"=\s*DFF\s*\(", txt, re.I))
        try:
            k = parse_bench(p)
        except Exception as e:
            print(f"{p}: PARSE ERROR: {e}"); continue
        gates = len(k.gates) - len(k.inputs)
        print(f"{k.name:<10}{len(k.inputs) - dff:>5}{len(k.outputs) - dff:>5}{dff:>6}{gates:>7}"
              f"{len(k.inputs):>8}{len(k.outputs):>8}{max(k.level.values()):>7}")
        # note: PO column = declared outputs only when no DFF input doubles as a declared output

if __name__ == "__main__":
    main(sys.argv[1:])
