"""
compare_atalanta.py -- independent cross-check against Atalanta (FAN-based ATPG with a built-in HOPE option).

For every circuit it (1) runs Atalanta (deterministic phase only, no random phase, no compaction, same backtrack limit),
(2) compares fault counts, redundant/aborted counts and coverage with our PODEM results in data_final/,
(3) re-simulates ATALANTA'S test vectors in OUR fault simulator on OUR collapsed fault list and compares the
    resulting coverage with the coverage Atalanta reports (agreement = same fault model and detection semantics).

Usage: python compare_atalanta.py --atalanta /path/to/atalanta [--circuits c432,c499 ...] [--limit 10000]
Build Atalanta:  git clone https://github.com/hsluoyz/Atalanta && cd Atalanta && make   (set ATALANTA_MAN to its folder for -h help)
"""
import argparse, csv, os, re, subprocess, tempfile
import pandas as pd
from testscope import parse_bench
from collapse import collapse_faults
from faultsim import FaultSim

ISCAS85 = ["c432", "c499", "c880", "c1355", "c1908", "c2670", "c3540", "c5315", "c6288", "c7552"]
PAT = {"faults": r"Number of collapsed faults\s*:\s*(\d+)", "redundant": r"identified redundant faults\s*:\s*(\d+)",
       "aborted": r"Number of aborted faults\s*:\s*(\d+)", "coverage": r"Fault coverage\s*:\s*([\d.]+)",
       "patterns": r"Number of test patterns\s*:\s*(\d+)", "backtracks": r"Total number of backtrackings\s*:\s*(\d+)"}

def run_atalanta(exe, bench, limit, workdir, extra=()):
    name = os.path.basename(bench)       # Atalanta rejects CRLF line endings, so write an LF-normalised copy
    open(os.path.join(workdir, name), "wb").write(open(bench, "rb").read().replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
    env = dict(os.environ, ATALANTA_MAN=os.path.dirname(os.path.abspath(exe)))
    out = subprocess.run([exe, "-b", str(limit), "-r", "0", "-N", "-s", "1", "-v", *extra, name], cwd=workdir, env=env,
                         capture_output=True, text=True, errors="replace", timeout=3600).stdout
    res = {k: float(re.search(p, out).group(1)) for k, p in PAT.items()}
    cpu = re.findall(r"Total\s*:\s*([\d.]+) Secs", out); res["cpu_s"] = float(cpu[-1]) if cpu else float("nan")
    return res, os.path.join(workdir, name.replace(".bench", ".test"))

def read_vectors(path):
    txt = open(path, errors="replace").read().splitlines(); pis, i = [], 0
    while i < len(txt) and not txt[i].startswith("* Primary inputs"): i += 1
    i += 1
    while i < len(txt) and not txt[i].startswith("* Primary outputs"):      # the input list can wrap over several lines
        pis += txt[i].split(); i += 1
    pats = [m.group(1) for l in txt if (m := re.match(r"\s*\d+:\s*([01Xx]+)\s+[01Xx]+", l))]
    assert all(len(p) == len(pis) for p in pats), "pattern width differs from the number of listed inputs"
    return pis, pats

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--atalanta", required=True); ap.add_argument("--circuits", default=",".join(ISCAS85))
    ap.add_argument("--bench-dir", default="benchmarks"); ap.add_argument("--data-dir", default="data_final")
    ap.add_argument("--hope", action="store_true", help="also run Atalanta with its built-in HOPE fault simulator (-H)"); ap.add_argument("--limit", type=int, default=10000); ap.add_argument("--out", default="results_verification")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); rows = []
    for c in a.circuits.split(","):
        bench = os.path.join(a.bench_dir, c + ".bench"); ckt = parse_bench(bench); reps, _ = collapse_faults(ckt)
        with tempfile.TemporaryDirectory() as wd:
            at, tfile = run_atalanta(a.atalanta, bench, a.limit, wd); pis, pats = read_vectors(tfile)
        P = len(pats); vals = {n: 0 for n in ckt.inputs}
        for p, bits in enumerate(pats):
            for n, b in zip(pis, bits):
                if b == "1": vals[n] |= 1 << p
        fs = FaultSim(ckt, n_patterns=P, pi_values=vals); det = sum(1 for f in reps if fs.detect_mask(f))
        d = pd.read_csv(os.path.join(a.data_dir, c + ".csv")); n = len(d); st = d["status_first"]
        hit = [bool(fs.detect_mask(f)) for f in reps]            # detected by Atalanta's vectors in OUR simulator
        contradictions = int(sum(h and s == "redundant" for h, s in zip(hit, st)))   # our 'redundant' proofs must never be detected
        hope = None
        if a.hope:
            with tempfile.TemporaryDirectory() as wd2: hope = run_atalanta(a.atalanta, bench, a.limit, wd2, ["-H"])[0]
        rows.append({"circuit": c, "faults_ours": n, "faults_atalanta": int(at["faults"]),
                     "redundant_ours": int((st == "redundant").sum()), "redundant_atalanta": int(at["redundant"]),
                     "aborted_ours": int((st == "aborted").sum()), "aborted_atalanta": int(at["aborted"]),
                     "cov_ours_pct": round(100 * (st == "detected").sum() / n, 3), "cov_atalanta_reported_pct": at["coverage"],
                     "cov_atalanta_vectors_in_our_sim_pct": round(100 * det / len(reps), 3), "atalanta_patterns": int(at["patterns"]),
                     "backtracks_ours": int(d["backtracks_first"].sum()), "backtracks_atalanta": int(at["backtracks"]), "atalanta_cpu_s": at["cpu_s"], "our_redundant_but_detected_by_atalanta_vectors": contradictions,
                     "cov_atalanta_hope_pct": (hope["coverage"] if hope else ""), "atalanta_hope_cpu_s": (hope["cpu_s"] if hope else "")})
        print(rows[-1], flush=True)
    out = os.path.join(a.out, "atalanta_comparison.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print("wrote", out)

if __name__ == "__main__":
    main()
