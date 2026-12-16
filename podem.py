"""
podem.py -- instrumented PODEM (Goel 1981) for single stuck-at faults.

* 5-valued algebra {0,1,X,D,D'} realised as a (good, faulty) pair that is collapsed to X
  whenever either component is unknown.
* Event-driven implication (only the fan-out cone of a changed PI is re-evaluated).
* Instrumentation per fault: backtracks, decisions, implications (gate evaluations), CPU time.
* Backtrace heuristics (the experimental knob for the SCOAP-circularity ablation):
    first  : first unassigned input in netlist order        (testability-neutral, default)
    random : random unassigned input (seeded)               (testability-neutral)
    scoap  : easiest input if one input suffices, hardest if all are needed (classic SCOAP guidance)
* Backtrack counting: one backtrack = one FAIL state (conflict / no D-frontier / no X-path)
  that forces PODEM to reverse a decision. Status: detected | redundant (search exhausted)
  | aborted (backtrack limit hit).

Usage: python podem.py benchmarks/c17.bench [--heuristic first|random|scoap] [--limit 10000]
                       [--faults collapsed|all] [--no-verify] [-o out.csv]
"""
import argparse, csv, heapq, random, sys, time
from testscope import (parse_bench, scoap, cop, enumerate_faults, fault_features,
                       fault_label, simulate)
from collapse import collapse_faults

X = 2
INVERTING = {"NAND", "NOR", "NOT", "XNOR"}
SUCCESS, CONT, FAIL = 0, 1, 2

def ev3(t, xs):
    if t in ("AND", "NAND"):   r = 0 if 0 in xs else (X if X in xs else 1)
    elif t in ("OR", "NOR"):   r = 1 if 1 in xs else (X if X in xs else 0)
    elif t in ("XOR", "XNOR"): r = X if X in xs else (sum(xs) & 1)
    else:                      r = xs[0]                      # NOT / BUF
    if r != X and t in INVERTING: r ^= 1
    return r

class Podem:
    def __init__(self, ckt, heuristic="first", backtrack_limit=10000, xpath=True, seed=1):
        self.ckt, self.heur, self.limit, self.use_xpath = ckt, heuristic, backtrack_limit, xpath
        self.rng, self.seed = random.Random(seed), seed
        order = ckt.order
        self.idx = {n: i for i, n in enumerate(order)}
        idx = self.idx
        self.N = len(order)
        self.gt = [ckt.gates[n].type for n in order]
        self.ins = [[idx[s] for s in ckt.gates[n].inputs] for n in order]
        self.fo = [[(idx[m], i) for (m, i) in ckt.fanout[n]] for n in order]
        self.lvl = [ckt.level[n] for n in order]
        self.is_pi = [t == "INPUT" for t in self.gt]
        po = set(ckt.outputs)
        self.is_po = [n in po for n in order]
        self.pis = [i for i in range(self.N) if self.is_pi[i]]
        S = scoap(ckt)
        self.cc0 = [S["cc0"][n] for n in order]
        self.cc1 = [S["cc1"][n] for n in order]
        self.co = [S["co"][n] for n in order]

    # ---------------- implication ----------------
    def _eval(self, n):
        self.impl += 1
        t, ins, g, f = self.gt[n], self.ins[n], self.g, self.f
        ng = ev3(t, [g[s] for s in ins])
        if ng == X: return X, X
        if n == self.site and self.dest is None:
            nf = self.v
        else:
            fx = [f[s] for s in ins]
            if n == self.dest: fx[self.pin] = self.v
            nf = ev3(t, fx)
            if nf == X: return X, X
        return ng, nf

    def _set(self, n, ng, nf):
        self.g[n], self.f[n] = ng, nf
        if ng != X and ng != nf: self.dset.add(n)
        else: self.dset.discard(n)

    def _propagate(self, n0):
        heap, inq = [], set()
        for (m, _) in self.fo[n0]:
            inq.add(m); heapq.heappush(heap, (self.lvl[m], m))
        while heap:
            _, n = heapq.heappop(heap); inq.discard(n)
            ng, nf = self._eval(n)
            if ng != self.g[n] or nf != self.f[n]:
                self._set(n, ng, nf)
                for (m, _) in self.fo[n]:
                    if m not in inq:
                        inq.add(m); heapq.heappush(heap, (self.lvl[m], m))

    def _assign(self, pi, val):
        nf = val
        if val != X and pi == self.site and self.dest is None: nf = self.v
        self._set(pi, val, nf)
        self._propagate(pi)

    # ---------------- search helpers ----------------
    def _frontier(self):
        g, c = self.g, set()
        for n in self.dset:
            for (m, _) in self.fo[n]:
                if g[m] == X: c.add(m)
        if self.dest is not None and g[self.site] == 1 - self.v and g[self.dest] == X:
            c.add(self.dest)
        return c

    def _xpath(self, cands):
        g, seen, st = self.g, set(), list(cands)
        while st:
            n = st.pop()
            if n in seen: continue
            seen.add(n)
            if self.is_po[n]: return True
            for (m, _) in self.fo[n]:
                if g[m] == X and m not in seen: st.append(m)
        return False

    def _status(self):
        for n in self.dset:
            if self.is_po[n]: return SUCCESS
        gs = self.g[self.site]
        if gs == X: self._cands = None; return CONT
        if gs == self.v: return FAIL                       # cannot activate
        c = self._frontier()
        if not c: return FAIL
        if self.use_xpath and not self._xpath(c): return FAIL
        self._cands = c
        return CONT

    def _pick(self, xs, want, easy):
        if len(xs) == 1: return xs[0]
        if self.heur == "first":  return xs[0]
        if self.heur == "random": return self.rng.choice(xs)
        cc = self.cc1 if want == 1 else self.cc0
        return min(xs, key=cc.__getitem__) if easy else max(xs, key=cc.__getitem__)

    def _objective(self):
        if self._cands is None:
            return self.site, 1 - self.v
        cands = sorted(self._cands)
        if self.heur == "random": d = self.rng.choice(cands)
        elif self.heur == "scoap": d = min(cands, key=self.co.__getitem__)
        else: d = cands[0]
        t = self.gt[d]
        xs = [s for s in self.ins[d] if self.g[s] == X]
        nc = 1 if t in ("AND", "NAND") else 0
        return self._pick(xs, nc, easy=True), nc

    def _backtrace(self, n, val):
        g = self.g
        while not self.is_pi[n]:
            t, ins = self.gt[n], self.ins[n]
            vc = val ^ 1 if t in INVERTING else val
            xs = [s for s in ins if g[s] == X]
            if t in ("NOT", "BUF"):
                n, val = ins[0], vc; continue
            if t in ("AND", "NAND"):   want, allc = vc, vc == 1
            elif t in ("OR", "NOR"):   want, allc = vc, vc == 0
            else:
                par = 0
                for s in ins:
                    if g[s] != X: par ^= g[s]
                want, allc = vc ^ par, False
            n, val = self._pick(xs, want, easy=not allc), want
        return n, val

    # ---------------- main entry ----------------
    def run_fault(self, fault):
        self.site = self.idx[fault.site]
        self.dest = None if fault.dest is None else self.idx[fault.dest]
        self.pin, self.v = fault.pin, fault.value
        self.rng.seed(f"{self.seed}|{fault.site}|{fault.dest}|{fault.pin}|{fault.value}")  # reproducible per fault
        self.g, self.f, self.dset, self.impl = [X] * self.N, [X] * self.N, set(), 0
        stack, decisions, backtracks, status = [], 0, 0, None
        t0 = time.process_time_ns()
        while True:
            st = self._status()
            if st == SUCCESS: status = "detected"; break
            if st == CONT:
                pi, val = self._backtrace(*self._objective())
                stack.append([pi, val, False]); self._assign(pi, val); decisions += 1
                continue
            backtracks += 1
            if backtracks > self.limit: status = "aborted"; break
            while stack and stack[-1][2]:
                self._assign(stack.pop()[0], X)
            if not stack: status = "redundant"; break
            top = stack[-1]; top[1] ^= 1; top[2] = True; self._assign(top[0], top[1])
        cpu_us = (time.process_time_ns() - t0) / 1000
        cube = None
        if status == "detected":
            cube = {self.ckt.order[p]: self.g[p] for p in self.pis}
        return {"status": status, "backtracks": backtracks, "decisions": decisions,
                "implications": self.impl, "cpu_us": round(cpu_us, 1)}, cube

def verify_cube(ckt, fault, cube, rng):
    """Any filling of the X's in the cube must expose the fault at some PO."""
    for mode in ("zero", "one", "rand", "rand"):
        a = {n: (v if v != X else (0 if mode == "zero" else 1 if mode == "one" else rng.randint(0, 1)))
             for n, v in cube.items()}
        good, bad = simulate(ckt, a), simulate(ckt, a, fault)
        if not any(good[o] != bad[o] for o in ckt.outputs): return False
    return True

def run_atpg(ckt, faults, heuristic="first", limit=10000, verify=True, seed=1):
    S, C = scoap(ckt), cop(ckt)
    eng, rng, rows = Podem(ckt, heuristic, limit, seed=seed), random.Random(seed), []
    for f in faults:
        res, cube = eng.run_fault(f)
        row = fault_features(ckt, S, C, f); row.update(res)
        row["heuristic"] = heuristic
        if verify and cube is not None:
            row["verified"] = verify_cube(ckt, f, cube, rng)
        rows.append(row)
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("--heuristic", default="first", choices=["first", "random", "scoap"])
    ap.add_argument("--limit", type=int, default=10000); ap.add_argument("--faults", default="collapsed", choices=["collapsed", "all"])
    ap.add_argument("--no-verify", action="store_true"); ap.add_argument("-o", default=None)
    a = ap.parse_args()
    ckt = parse_bench(a.bench)
    faults = collapse_faults(ckt)[0] if a.faults == "collapsed" else enumerate_faults(ckt)
    t0 = time.time()
    rows = run_atpg(ckt, faults, a.heuristic, a.limit, verify=not a.no_verify)
    out = a.o or f"{ckt.name}_podem_{a.heuristic}.csv"
    with open(out, "w", newline="") as fh:
        keys = list(rows[0].keys()) + (["verified"] if "verified" not in rows[0] else [])
        w = csv.DictWriter(fh, fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)
    cnt = {s: sum(r["status"] == s for r in rows) for s in ("detected", "redundant", "aborted")}
    bt = [r["backtracks"] for r in rows]
    bad = [r["fault"] for r in rows if r.get("verified") is False]
    print(f"{ckt.name} [{a.heuristic}] {len(rows)} faults ({a.faults}): {cnt}  "
          f"backtracks total={sum(bt)} mean={sum(bt)/len(bt):.2f} max={max(bt)}  "
          f"zero-backtrack={sum(b == 0 for b in bt)/len(bt):.0%}  wall={time.time()-t0:.1f}s -> {out}")
    if not a.no_verify:
        print("cube verification:", "ALL OK" if not bad else f"FAILED for {bad}")

if __name__ == "__main__":
    main()
