"""
faultsim.py -- pattern-parallel, event-driven single-stuck-at fault simulator (Step 5).

All patterns are simulated at once: each node holds one Python big-int whose bit p is the node's
value under pattern p. For every fault only the fan-out cone of the fault site is re-evaluated, and
propagation stops where the faulty value equals the good value.

Per fault it returns the detecting-pattern bitmask, from which we derive
  rp_count : number of patterns that detect it   (empirical detection probability = count / P)
  rp_first : index of the first detecting pattern (random-pattern resistance; -1 = never detected)
Modes: random patterns (default) or exhaustive (<= ~22 inputs, used by the validation scripts).
"""
import heapq, random

def ev_int(t, xs, mask):
    if t in ("AND", "NAND"):
        v = mask
        for x in xs: v &= x
    elif t in ("OR", "NOR"):
        v = 0
        for x in xs: v |= x
    elif t in ("XOR", "XNOR"):
        v = 0
        for x in xs: v ^= x
    else:
        v = xs[0]
    return v ^ mask if t in ("NAND", "NOR", "XNOR", "NOT") else v

def exhaustive_inputs(n):
    pats = []
    for i in range(n):
        v, length = ((1 << (1 << i)) - 1) << (1 << i), 1 << (i + 1)
        while length < (1 << n): v |= v << length; length *= 2
        pats.append(v)
    return pats

class FaultSim:
    def __init__(self, ckt, n_patterns=10000, seed=1, exhaustive=False, pi_values=None):
        self.ckt = ckt; order = ckt.order
        self.idx = {n: i for i, n in enumerate(order)}
        idx = self.idx
        self.gt = [ckt.gates[n].type for n in order]
        self.ins = [[idx[s] for s in ckt.gates[n].inputs] for n in order]
        self.fo = [[idx[m] for (m, _) in ckt.fanout[n]] for n in order]
        self.lvl = [ckt.level[n] for n in order]
        po = set(ckt.outputs); self.is_po = [n in po for n in order]
        npi = len(ckt.inputs)
        if pi_values is not None:
            vals, self.P = [pi_values[n] for n in ckt.inputs], n_patterns
        elif exhaustive:
            self.P = 1 << npi; vals = exhaustive_inputs(npi)
        else:
            rng = random.Random(seed); self.P = n_patterns
            vals = [rng.getrandbits(self.P) for _ in range(npi)]
        self.mask = (1 << self.P) - 1
        pi_val = dict(zip(ckt.inputs, vals))
        self.good = []
        for i, n in enumerate(order):
            if self.gt[i] == "INPUT": self.good.append(pi_val[n])
            else: self.good.append(ev_int(self.gt[i], [self.good[s] for s in self.ins[i]], self.mask))

    def detect_mask(self, fault):
        good, mask, ins, gt = self.good, self.mask, self.ins, self.gt
        forced = mask if fault.value else 0
        site, fv = self.idx[fault.site], {}
        if fault.dest is None:
            if good[site] == forced: return 0
            fv[site] = forced; seed = site
        else:
            d = self.idx[fault.dest]
            xs = [good[s] for s in ins[d]]; xs[fault.pin] = forced
            v = ev_int(gt[d], xs, mask)
            if v == good[d]: return 0
            fv[d] = v; seed = d
        heap, inq = [], set()
        for m in self.fo[seed]:
            if m not in inq: inq.add(m); heapq.heappush(heap, (self.lvl[m], m))
        while heap:
            _, m = heapq.heappop(heap)
            v = ev_int(gt[m], [fv.get(s, good[s]) for s in ins[m]], mask)
            if v != good[m]:
                fv[m] = v
                for k in self.fo[m]:
                    if k not in inq: inq.add(k); heapq.heappush(heap, (self.lvl[k], k))
        det = 0
        for n, v in fv.items():
            if self.is_po[n]: det |= v ^ good[n]
        return det

    def stats(self, fault):
        m = self.detect_mask(fault)
        return (m.bit_count(), (m & -m).bit_length() - 1 if m else -1)

def coverage_curve(firsts, checkpoints):
    """Fraction of faults first detected within the first k patterns, for each checkpoint k."""
    n = len(firsts)
    return {k: sum(1 for f in firsts if 0 <= f < k) / n for k in checkpoints}
