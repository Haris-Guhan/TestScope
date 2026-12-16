"""
validate_faultsim.py -- the fast fault simulator must agree EXACTLY with two independent oracles:
  (a) exhaustive bit-parallel full-circuit simulation (validate_podem.bp_values)
  (b) the slow per-pattern, dict-based simulator in testscope.simulate (random patterns)
Run: python validate_faultsim.py
"""
import os, random, tempfile
from testscope import parse_bench, enumerate_faults, simulate
from validate_podem import bp_values, detect_mask, random_bench
from faultsim import FaultSim

def check_exhaustive(ckt, tag):
    good, fs = bp_values(ckt), FaultSim(ckt, exhaustive=True)
    faults = enumerate_faults(ckt)
    for f in faults:
        assert fs.detect_mask(f) == detect_mask(ckt, f, good), f"{tag}: mismatch on {f}"
    return len(faults)

def check_random_vs_naive(ckt, tag, P=48, seed=5):
    rng = random.Random(seed)
    pats = [{n: rng.randint(0, 1) for n in ckt.inputs} for _ in range(P)]
    pi_values = {n: sum(p[n] << k for k, p in enumerate(pats)) for n in ckt.inputs}
    fs = FaultSim(ckt, n_patterns=P, pi_values=pi_values)
    goods = [simulate(ckt, p) for p in pats]
    faults = enumerate_faults(ckt)
    for f in rng.sample(faults, min(40, len(faults))):
        naive = 0
        for k, p in enumerate(pats):
            bad = simulate(ckt, p, f)
            if any(goods[k][o] != bad[o] for o in ckt.outputs): naive |= 1 << k
        assert fs.detect_mask(f) == naive, f"{tag}: random-pattern mismatch on {f}"

def main():
    here = os.path.dirname(os.path.abspath(__file__)); total = 0
    for name in ("c17", "fulladder", "redundant"):
        ckt = parse_bench(os.path.join(here, "benchmarks", name + ".bench"))
        total += check_exhaustive(ckt, name); check_random_vs_naive(ckt, name)
    for seed in range(30):
        with tempfile.NamedTemporaryFile("w", suffix=".bench", delete=False) as fh:
            fh.write(random_bench(seed)); p = fh.name
        ckt = parse_bench(p, f"rand{seed}"); os.unlink(p)
        total += check_exhaustive(ckt, f"rand{seed}"); check_random_vs_naive(ckt, f"rand{seed}", seed=seed)
    print(f"fault simulator: {total} faults, detecting-pattern masks identical to both oracles. OK")

if __name__ == "__main__":
    main()
