"""
verilog_reverify.py -- fault-injected RTL-level re-verification of our PODEM test vectors.

For sampled faults: PODEM generates a test cube; the netlist is exported as structural Verilog (gate primitives) with the
fault physically injected (stem fault = net tied to a constant, branch fault = one gate pin tied to a constant); a
testbench applies the vector (X filled with 0 AND with 1) to the fault-free design and to the faulted design and checks
that the outputs differ.  Pure Verilog-2001, so the generated files run unchanged in ModelSim / Questa:
        vlog netlist_tb.v && vsim -c tb -do "run -all; quit"
This script drives Icarus Verilog (iverilog/vvp) instead, because ModelSim is commercial. Also writes the .v files.

Usage: python verilog_reverify.py --circuits c17,c432 --faults 100 [--limit 1000] [--simulator iverilog] [--keep-files]
"""
import argparse, os, random, re, subprocess, tempfile
from testscope import parse_bench, fault_label
from collapse import collapse_faults
from podem import Podem, X

def vn(n): return "n_" + re.sub(r"\W", "_", n)
PRIM = {"AND": "and", "NAND": "nand", "OR": "or", "NOR": "nor", "XOR": "xor", "XNOR": "xnor", "NOT": "not", "BUF": "buf"}

def netlist(ckt, mod, fault=None):
    outs = list(dict.fromkeys(ckt.outputs)); k = f"1'b{fault.value}" if fault else None
    L = [f"module {mod}(input [{len(ckt.inputs) - 1}:0] pi, output [{len(outs) - 1}:0] po);"]
    for i, n in enumerate(ckt.inputs):
        stem = fault and fault.dest is None and fault.site == n
        L.append(f"  wire {vn(n)} = {k if stem else f'pi[{i}]'};")
    for n in ckt.order:
        g = ckt.gates[n]
        if g.type == "INPUT": continue
        ins = [k if (fault and fault.dest == n and fault.pin == i) else vn(s) for i, s in enumerate(g.inputs)]
        stem = fault and fault.dest is None and fault.site == n
        L.append(f"  wire {vn(n)}_r; {PRIM[g.type]} ({vn(n)}_r, {', '.join(ins)});")
        L.append(f"  wire {vn(n)} = {k if stem else vn(n) + '_r'};")
    L += [f"  assign po[{j}] = {vn(o)};" for j, o in enumerate(outs)] + ["endmodule"]
    return "\n".join(L)

def testbench(ckt, items):
    """items: list of (fault, [vector_str, ...]) ; vector_str is an MSB-first binary string over the PIs."""
    W, O = len(ckt.inputs), len(dict.fromkeys(ckt.outputs)); L = ["module tb;", f"  reg [{W - 1}:0] pi; wire [{O - 1}:0] g;", "  good_ckt gd(pi, g);"]
    for k in range(len(items)): L.append(f"  wire [{O - 1}:0] f{k}; flt{k} u{k}(pi, f{k});")
    L.append("  initial begin")
    for k, (f, vecs) in enumerate(items):
        lab = fault_label(f); L.append(f"    // fault {k}: {lab}")
        for v in vecs: L.append(f"    pi = {W}'b{v}; #1; if (g !== f{k}) $display(\"DET  {k} {lab}\"); else $display(\"MISS {k} {lab}\");")
    L += ["    $finish;", "  end", "endmodule"]
    return "\n".join(L)

def vector(ckt, cube, fill, rng):
    bits = [cube[n] if cube[n] != X else (0 if fill == 0 else 1 if fill == 1 else rng.randint(0, 1)) for n in ckt.inputs]
    return "".join(str(b) for b in reversed(bits))            # pi[0] is the LSB -> reversed for a binary literal

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--circuits", default="c17,c432"); ap.add_argument("--bench-dir", default="benchmarks")
    ap.add_argument("--faults", type=int, default=100); ap.add_argument("--limit", type=int, default=1000); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--simulator", default="iverilog"); ap.add_argument("--out", default="verilog_check"); ap.add_argument("--keep-files", action="store_true"); ap.add_argument("--control", action="store_true", help="negative control: use random vectors instead of PODEM vectors (misses are expected)")
    a = ap.parse_args(); rng = random.Random(a.seed); total_det = total = 0
    for c in a.circuits.split(","):
        ckt = parse_bench(os.path.join(a.bench_dir, c + ".bench")); reps, _ = collapse_faults(ckt); eng = Podem(ckt, "first", a.limit)
        items = []
        for f in rng.sample(reps, len(reps)):
            if len(items) >= a.faults: break
            res, cube = eng.run_fault(f)
            if a.control and cube: cube = {n: rng.randint(0, 1) for n in ckt.inputs}
            if cube: items.append((f, [vector(ckt, cube, 0, rng), vector(ckt, cube, 1, rng), vector(ckt, cube, 2, rng)]))
        d = a.out if a.keep_files else tempfile.mkdtemp(); os.makedirs(d, exist_ok=True)
        src = netlist(ckt, "good_ckt") + "\n" + "\n".join(netlist(ckt, f"flt{k}", f) for k, (f, _) in enumerate(items)) + "\n" + testbench(ckt, items)
        vfile = os.path.join(d, f"{c}_tb.v"); open(vfile, "w").write(src)
        subprocess.run([a.simulator, "-o", os.path.join(d, c + ".vvp"), vfile], check=True, capture_output=True)
        out = subprocess.run(["vvp", os.path.join(d, c + ".vvp")], capture_output=True, text=True).stdout
        det = [int(m.group(1)) for m in re.finditer(r"DET\s+(\d+)", out)]; miss = [int(m.group(1)) for m in re.finditer(r"MISS\s+(\d+)", out)]
        bad = {k for k in miss}                                   # a fault passes only if all 3 fillings detect it
        ok = sum(1 for k in range(len(items)) if k not in bad and det.count(k) == 3)
        total_det += ok; total += len(items)
        print(f"{c:<7} {len(items):>4} faults injected in Verilog, {ok:>4} detected by all 3 X-fillings, {len(items) - ok} not  ({len(ckt.gates) - len(ckt.inputs)} gates)", flush=True)
    print(f"TOTAL {total_det}/{total} PODEM test vectors confirmed by gate-level Verilog fault injection")

if __name__ == "__main__":
    main()
