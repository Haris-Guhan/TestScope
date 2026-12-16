"""
validate_podem.py -- independent checks of fault collapsing and PODEM.

Oracle = bit-parallel EXHAUSTIVE simulation (every input vector at once, Python big ints).
  1. Collapsing: all faults in a class must have IDENTICAL sets of detecting vectors.
  2. PODEM: 'detected' iff exhaustively detectable, 'redundant' iff not; cubes verified.
Runs on the bundled benchmarks plus random reconvergent circuits (with XOR/XNOR).
Run: python validate_podem.py
"""
import os, random, sys, tempfile
from testscope import parse_bench, enumerate_faults, fault_label
from collapse import collapse_faults
from podem import Podem, verify_cube, X

def bp_values(ckt, fault=None):
    n = len(ckt.inputs); N = 1 << n; mask = (1 << N) - 1
    val = {}
    pat = {}
    for i, name in enumerate(ckt.inputs):
        v, length = ((1 << (1 << i)) - 1) << (1 << i), 1 << (i + 1)
        while length < N: v |= v << length; length *= 2
        pat[name] = v
    for nme in ckt.order:
        g = ckt.gates[nme]
        if g.type == "INPUT": v = pat[nme]
        else:
            xs = []
            for i, s in enumerate(g.inputs):
                x = val[s]
                if fault and fault.dest == nme and fault.pin == i: x = mask if fault.value else 0
                xs.append(x)
            t = g.type
            if t in ("AND", "NAND"):
                v = mask
                for x in xs: v &= x
            elif t in ("OR", "NOR"):
                v = 0
                for x in xs: v |= x
            elif t in ("XOR", "XNOR"):
                v = 0
                for x in xs: v ^= x
            else: v = xs[0]
            if t in ("NAND", "NOR", "XNOR", "NOT"): v ^= mask
        if fault and fault.dest is None and fault.site == nme: v = mask if fault.value else 0
        val[nme] = v
    return val

def detect_mask(ckt, fault, good):
    bad = bp_values(ckt, fault)
    m = 0
    for o in ckt.outputs: m |= good[o] ^ bad[o]
    return m

def random_bench(seed, n_in=10, n_gates=45):
    rng = random.Random(seed)
    names = [f"i{k}" for k in range(n_in)]; lines = [f"INPUT({n})" for n in names]; used = set(); gl = []
    for g in range(n_gates):
        t = rng.choice(["AND", "NAND", "OR", "NOR", "XOR", "XNOR", "NOT", "AND", "OR", "NAND"])
        k = 1 if t == "NOT" else rng.choice([2, 2, 3])
        pool = names[-12:] if rng.random() < 0.6 else names
        ins = rng.sample(pool, min(k, len(pool))); used.update(ins)
        nm = f"g{g}"; gl.append(f"{nm} = {t}({', '.join(ins)})"); names.append(nm)
    outs = [n for n in names[n_in:] if n not in used] + rng.sample(names[n_in:], 2)
    lines += [f"OUTPUT({o})" for o in dict.fromkeys(outs)] + gl
    return "\n".join(lines)

def check(ckt, tag, heuristics=("first", "random", "scoap")):
    good = bp_values(ckt)
    allf = enumerate_faults(ckt); reps, classes = collapse_faults(ckt)
    dm = {f: detect_mask(ckt, f, good) for f in allf}
    for r, mem in classes.items():
        assert all(dm[m] == dm[r] for m in mem), f"{tag}: class of {fault_label(r)} not equivalent"
    stats = {"detected": 0, "redundant": 0}
    for h in heuristics:
        eng, rng = Podem(ckt, h), random.Random(0)
        for f in reps:
            res, cube = eng.run_fault(f)
            truth = "detected" if dm[f] else "redundant"
            assert res["status"] == truth, f"{tag}/{h}: {fault_label(f)} PODEM={res['status']} truth={truth}"
            if cube is not None: assert verify_cube(ckt, f, cube, rng), f"{tag}/{h}: bad cube {fault_label(f)}"
            if h == heuristics[0]: stats[truth] += 1
    return len(allf), len(reps), stats

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("c17", "fulladder", "redundant"):
        ckt = parse_bench(os.path.join(here, "benchmarks", name + ".bench"))
        a, c, s = check(ckt, name)
        print(f"{name:<10} all={a:>3} collapsed={c:>3}  truth={s}   collapsing + PODEM (3 heuristics) OK")
    tot = {"detected": 0, "redundant": 0}; nf = 0
    for seed in range(40):
        with tempfile.NamedTemporaryFile("w", suffix=".bench", delete=False) as fh:
            fh.write(random_bench(seed)); p = fh.name
        ckt = parse_bench(p, f"rand{seed}"); os.unlink(p)
        a, c, s = check(ckt, f"rand{seed}"); nf += c
        for k in tot: tot[k] += s[k]
    print(f"40 random circuits: {nf} collapsed faults, truth={tot}  -> all statuses/equivalences agree with exhaustive oracle")

if __name__ == "__main__":
    main()
