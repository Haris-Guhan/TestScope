"""
testscope.py  --  TestScope core library (Steps 1-3 + fault enumeration)

  * .bench parser + levelization (full-scan DFFs become pseudo PI/PO)
  * SCOAP  (CC0, CC1, CO)  -- node level and gate-input-pin (fanout-branch) level
  * COP    (C1, O)         -- node level and pin level
  * stuck-at fault enumeration (uncollapsed: stems + fanout branches)
  * per-fault features: SCOAP difficulty, COP detection probability, -log2(dp)
  * plain logic simulator with single-fault injection (reused for fault sim later)

Usage:  python testscope.py benchmarks/c17.bench [-o c17_features.csv]
"""
import csv, math, re, sys
from collections import namedtuple, deque

INF = math.inf
Fault = namedtuple("Fault", "site dest pin value")   # dest=None -> stem fault

class Gate:
    __slots__ = ("name", "type", "inputs")
    def __init__(self, name, type_, inputs=()):
        self.name, self.type, self.inputs = name, type_, list(inputs)

class Circuit:
    def __init__(self, name="ckt"):
        self.name = name
        self.gates, self.inputs, self.outputs = {}, [], []
        self.order, self.fanout, self.level = [], {}, {}

# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------
_ALIAS = {"BUFF": "BUF", "BUF": "BUF", "NOT": "NOT", "INV": "NOT", "AND": "AND",
          "NAND": "NAND", "OR": "OR", "NOR": "NOR", "XOR": "XOR", "XNOR": "XNOR"}

def parse_bench(path, name=None):
    ckt = Circuit(name or re.sub(r"\.bench$", "", path.split("/")[-1]))
    dff_d = []
    for line in open(path):
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.match(r"INPUT\s*\(\s*(\S+?)\s*\)", line, re.I)
        if m:
            ckt.inputs.append(m.group(1)); ckt.gates[m.group(1)] = Gate(m.group(1), "INPUT"); continue
        m = re.match(r"OUTPUT\s*\(\s*(\S+?)\s*\)", line, re.I)
        if m:
            ckt.outputs.append(m.group(1)); continue
        m = re.match(r"(\S+)\s*=\s*(\w+)\s*\((.*)\)", line)
        if not m:
            raise ValueError(f"cannot parse: {line}")
        out, typ, args = m.group(1), m.group(2).upper(), [a.strip() for a in m.group(3).split(",")]
        if typ == "DFF":                       # full-scan assumption
            ckt.inputs.append(out); ckt.gates[out] = Gate(out, "INPUT"); dff_d.append(args[0]); continue
        if typ not in _ALIAS:
            raise ValueError(f"unsupported gate {typ}")
        ckt.gates[out] = Gate(out, _ALIAS[typ], args)
    ckt.outputs += [d for d in dff_d if d not in ckt.outputs]
    _levelize(ckt)
    return ckt

def _levelize(ckt):
    ckt.fanout = {n: [] for n in ckt.gates}
    indeg = {}
    for n, g in ckt.gates.items():
        indeg[n] = len(g.inputs)
        for i, s in enumerate(g.inputs):
            if s not in ckt.gates:
                raise ValueError(f"undefined net {s} feeding {n}")
            ckt.fanout[s].append((n, i))
    q = deque(n for n, d in indeg.items() if d == 0)
    ckt.level = {n: 0 for n in q}
    while q:
        n = q.popleft(); ckt.order.append(n)
        for (m, _) in ckt.fanout[n]:
            ckt.level[m] = max(ckt.level.get(m, 0), ckt.level[n] + 1)
            indeg[m] -= 1
            if indeg[m] == 0:
                q.append(m)
    if len(ckt.order) != len(ckt.gates):
        raise ValueError("combinational loop detected")
    for o in ckt.outputs:
        if o not in ckt.gates:
            raise ValueError(f"undefined output {o}")

# --------------------------------------------------------------------------
# SCOAP
# --------------------------------------------------------------------------
def scoap(ckt):
    """Returns dict with cc0, cc1, co (per node) and co_pin[(gate, pin)]."""
    cc0, cc1, co, co_pin = {}, {}, {}, {}
    for n in ckt.order:
        g = ckt.gates[n]; t = g.type
        if t == "INPUT":
            cc0[n] = cc1[n] = 1; continue
        a0 = [cc0[s] for s in g.inputs]; a1 = [cc1[s] for s in g.inputs]
        if t in ("AND", "NAND"):
            c1, c0 = sum(a1) + 1, min(a0) + 1
            if t == "NAND": c0, c1 = c1, c0
        elif t in ("OR", "NOR"):
            c0, c1 = sum(a0) + 1, min(a1) + 1
            if t == "NOR": c0, c1 = c1, c0
        elif t == "NOT":
            c0, c1 = a1[0] + 1, a0[0] + 1
        elif t == "BUF":
            c0, c1 = a0[0] + 1, a1[0] + 1
        else:                                   # XOR / XNOR, folded pairwise
            p0, p1 = a0[0], a1[0]
            for q0, q1 in zip(a0[1:], a1[1:]):
                p0, p1 = min(p0 + q0, p1 + q1), min(p0 + q1, p1 + q0)
            c0, c1 = p0 + 1, p1 + 1
            if t == "XNOR": c0, c1 = c1, c0
        cc0[n], cc1[n] = c0, c1

    outset = set(ckt.outputs)
    for n in reversed(ckt.order):
        best = 0 if n in outset else INF
        for (m, i) in ckt.fanout[n]:
            best = min(best, co_pin[(m, i)])
        co[n] = best
        g = ckt.gates[n]; t = g.type
        if t == "INPUT":
            continue
        for i in range(len(g.inputs)):
            others = [g.inputs[j] for j in range(len(g.inputs)) if j != i]
            if t in ("AND", "NAND"):   side = sum(cc1[s] for s in others)
            elif t in ("OR", "NOR"):   side = sum(cc0[s] for s in others)
            elif t in ("XOR", "XNOR"): side = sum(min(cc0[s], cc1[s]) for s in others)
            else:                      side = 0
            co_pin[(n, i)] = co[n] + side + 1
    return {"cc0": cc0, "cc1": cc1, "co": co, "co_pin": co_pin}

# --------------------------------------------------------------------------
# COP
# --------------------------------------------------------------------------
def cop(ckt):
    """Returns dict with c1 (per node), o (per node), o_pin[(gate, pin)]."""
    c1, o, o_pin = {}, {}, {}
    for n in ckt.order:
        g = ckt.gates[n]; t = g.type
        if t == "INPUT":
            c1[n] = 0.5; continue
        p = [c1[s] for s in g.inputs]
        if t in ("AND", "NAND"):
            v = math.prod(p)
        elif t in ("OR", "NOR"):
            v = 1 - math.prod(1 - x for x in p)
        elif t in ("NOT", "BUF"):
            v = p[0]
        else:
            v = p[0]
            for q in p[1:]:
                v = v * (1 - q) + q * (1 - v)
        c1[n] = 1 - v if t in ("NAND", "NOR", "NOT", "XNOR") else v

    outset = set(ckt.outputs)
    for n in reversed(ckt.order):
        if n in outset:
            o[n] = 1.0
        else:                                   # stem: independent-branch union
            o[n] = 1 - math.prod(1 - o_pin[(m, i)] for (m, i) in ckt.fanout[n])
        g = ckt.gates[n]; t = g.type
        if t == "INPUT":
            continue
        for i in range(len(g.inputs)):
            others = [g.inputs[j] for j in range(len(g.inputs)) if j != i]
            if t in ("AND", "NAND"):   side = math.prod(c1[s] for s in others)
            elif t in ("OR", "NOR"):   side = math.prod(1 - c1[s] for s in others)
            else:                      side = 1.0
            o_pin[(n, i)] = o[n] * side
    return {"c1": c1, "o": o, "o_pin": o_pin}

# --------------------------------------------------------------------------
# Faults and per-fault features
# --------------------------------------------------------------------------
def enumerate_faults(ckt):
    """Uncollapsed stuck-at faults: every stem, plus every fanout branch."""
    outset, faults = set(ckt.outputs), []
    for n in ckt.order:
        faults += [Fault(n, None, None, v) for v in (0, 1)]
        if len(ckt.fanout[n]) + (n in outset) > 1:
            for (m, i) in ckt.fanout[n]:
                faults += [Fault(n, m, i, v) for v in (0, 1)]
    return faults

def fault_label(f):
    return f"{f.site}/sa{f.value}" if f.dest is None else f"{f.site}->{f.dest}.{f.pin}/sa{f.value}"

def fault_features(ckt, S, C, f):
    act = S["cc1"][f.site] if f.value == 0 else S["cc0"][f.site]   # need opposite value
    if f.dest is None:
        co, o = S["co"][f.site], C["o"][f.site]
    else:
        co, o = S["co_pin"][(f.dest, f.pin)], C["o_pin"][(f.dest, f.pin)]
    c1 = C["c1"][f.site]
    dp = (c1 if f.value == 0 else 1 - c1) * o
    return {"circuit": ckt.name, "fault": fault_label(f), "site": f.site,
            "kind": "stem" if f.dest is None else "branch", "stuck_at": f.value,
            "level": ckt.level[f.site], "cc_act": act, "co": co, "scoap_diff": act + co,
            "c1": c1, "o": o, "dp": dp, "cop_diff": -math.log2(dp) if dp > 0 else INF}

# --------------------------------------------------------------------------
# Logic simulation with single-fault injection
# --------------------------------------------------------------------------
def eval_gate(t, x):
    if t == "AND":  return int(all(x))
    if t == "NAND": return int(not all(x))
    if t == "OR":   return int(any(x))
    if t == "NOR":  return int(not any(x))
    if t == "XOR":  return sum(x) & 1
    if t == "XNOR": return 1 - (sum(x) & 1)
    if t == "NOT":  return 1 - x[0]
    if t == "BUF":  return x[0]
    raise ValueError(t)

def simulate(ckt, assign, fault=None):
    val = {}
    for n in ckt.order:
        g = ckt.gates[n]
        if g.type == "INPUT":
            v = assign[n]
        else:
            ins = []
            for i, s in enumerate(g.inputs):
                x = val[s]
                if fault and fault.dest == n and fault.pin == i:
                    x = fault.value
                ins.append(x)
            v = eval_gate(g.type, ins)
        if fault and fault.dest is None and fault.site == n:
            v = fault.value
        val[n] = v
    return val

# --------------------------------------------------------------------------
def main(argv):
    if len(argv) < 2:
        print(__doc__); return
    ckt = parse_bench(argv[1])
    S, C = scoap(ckt), cop(ckt)
    rows = [fault_features(ckt, S, C, f) for f in enumerate_faults(ckt)]
    out = argv[argv.index("-o") + 1] if "-o" in argv else f"{ckt.name}_features.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"{ckt.name}: {len(ckt.inputs)} PI, {len(ckt.outputs)} PO, "
          f"{len(ckt.gates) - len(ckt.inputs)} gates, depth {max(ckt.level.values())}, "
          f"{len(rows)} uncollapsed faults -> {out}")

if __name__ == "__main__":
    main(sys.argv)
