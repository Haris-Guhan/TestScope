"""
validate.py -- sanity checks on small circuits using EXHAUSTIVE simulation.

For circuits with <= ~20 inputs we can compute the exact signal probability and exact
fault-detection probability, then see how SCOAP and COP rank faults against that truth.
Run:  python validate.py benchmarks/c17.bench
"""
import itertools, math, sys
from testscope import *

def ranks(v):
    idx = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[idx[j + 1]] == v[idx[i]]: j += 1
        for k in range(i, j + 1): r[idx[k]] = (i + j) / 2 + 1
        i = j + 1
    return r

def spearman(x, y):
    rx, ry = ranks(x), ranks(y); n = len(x)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")

def exact(ckt, faults):
    n = len(ckt.inputs); N = 2 ** n
    ones = {g: 0 for g in ckt.gates}; det = {f: 0 for f in faults}
    for bits in itertools.product((0, 1), repeat=n):
        a = dict(zip(ckt.inputs, bits)); good = simulate(ckt, a)
        for g, v in good.items(): ones[g] += v
        for f in faults:
            bad = simulate(ckt, a, f)
            if any(good[o] != bad[o] for o in ckt.outputs): det[f] += 1
    return {g: c / N for g, c in ones.items()}, {f: c / N for f, c in det.items()}

def main(path):
    ckt = parse_bench(path); S, C = scoap(ckt), cop(ckt)
    faults = enumerate_faults(ckt)
    c1x, dpx = exact(ckt, faults)
    print(f"== {ckt.name}: {len(faults)} faults, {2**len(ckt.inputs)} exhaustive patterns")
    err = max(abs(c1x[n] - C["c1"][n]) for n in ckt.gates)
    print(f"max |COP C1 - exact C1| = {err:.4f}  (nonzero => reconvergent fanout)")
    rows = [(f, fault_features(ckt, S, C, f)) for f in faults]
    errs = [abs(r["dp"] - dpx[f]) for f, r in rows]
    print(f"max |COP dp - exact dp| = {max(errs):.4f}   mean = {sum(errs)/len(errs):.4f}")
    red = [fault_label(f) for f, _ in rows if dpx[f] == 0]
    print(f"redundant (never detected): {red if red else 'none'}")
    keep = [(f, r) for f, r in rows if dpx[f] > 0]
    truth = [-math.log2(dpx[f]) for f, _ in keep]
    print(f"Spearman vs exact -log2(dp), n={len(keep)}:  "
          f"SCOAP {spearman([r['scoap_diff'] for _, r in keep], truth):+.3f}   "
          f"COP {spearman([r['cop_diff'] for _, r in keep], truth):+.3f}")
    print("\nfault            scoap  cop_dp  exact_dp")
    for f, r in rows[:12]:
        print(f"{fault_label(f):<16} {r['scoap_diff']:>5} {r['dp']:>7.4f} {dpx[f]:>8.4f}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "benchmarks/c17.bench")
