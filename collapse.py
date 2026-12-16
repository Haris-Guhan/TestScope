"""
collapse.py -- structural stuck-at fault EQUIVALENCE collapsing.

Rules (gate input fault  <->  gate output fault):
  AND : in sa0 == out sa0      NAND: in sa0 == out sa1
  OR  : in sa1 == out sa1      NOR : in sa1 == out sa0
  NOT : sa0 == sa1', sa1 == sa0'   BUF: sa0 == sa0, sa1 == sa1       XOR/XNOR: none
A gate-input "line" is the driver's stem fault if the driver has a single destination,
otherwise the fanout-branch fault. Representative of each class = the member closest to the outputs.
No dominance collapsing is done (it would change which faults get an ATPG run).
"""
from testscope import Fault, enumerate_faults

_MAP = {"AND": {0: 0}, "NAND": {0: 1}, "OR": {1: 1}, "NOR": {1: 0},
        "NOT": {0: 1, 1: 0}, "BUF": {0: 0, 1: 1}}

def collapse_faults(ckt):
    """Returns (representatives, classes) where classes maps representative -> member list."""
    faults = enumerate_faults(ckt)
    parent = {f: f for f in faults}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[ra] = rb
    outset = set(ckt.outputs)
    def line_fault(s, g, i, v):
        if len(ckt.fanout[s]) + (s in outset) > 1: return Fault(s, g, i, v)
        return Fault(s, None, None, v)
    for gname in ckt.order:
        g = ckt.gates[gname]
        if g.type not in _MAP: continue
        for i, s in enumerate(g.inputs):
            for iv, ov in _MAP[g.type].items():
                union(line_fault(s, gname, i, iv), Fault(gname, None, None, ov))
    def pos(f):   # distance-to-input proxy: bigger = closer to outputs
        return ckt.level[f.site] if f.dest is None else ckt.level[f.dest] - 0.5
    groups = {}
    for f in faults: groups.setdefault(find(f), []).append(f)
    classes, reps = {}, []
    for f in faults:                                  # keep enumeration order
        r = find(f)
        if r in groups:
            members = groups.pop(r)
            rep = max(members, key=lambda m: (pos(m), -faults.index(m)))
            classes[rep] = members; reps.append(rep)
    return reps, classes
