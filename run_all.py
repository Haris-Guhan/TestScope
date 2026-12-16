"""
run_all.py -- build the TestScope dataset (one row per collapsed stuck-at fault).

For every circuit:  parse -> collapse -> SCOAP/COP features -> PODEM (one run per heuristic)
                    -> random-pattern fault simulation -> merge -> data/<circuit>.csv
Finally writes data/all.csv and prints a summary table.

Examples
  python run_all.py --iscas85                       # all ten ISCAS-85 circuits found in benchmarks/
  python run_all.py --circuits c17,c432 --heuristics first,scoap,random
  python run_all.py --iscas85 --limit 10000 --patterns 10000 --repeats 3

Columns
  features : circuit fault site kind stuck_at level cc_act co scoap_diff c1 o dp cop_diff
  PODEM    : status_<h> backtracks_<h> decisions_<h> implications_<h> cpu_us_<h>   (one set per heuristic)
  sim      : rp_count rp_first rp_dp rp_patterns       (random-pattern detection; rp_dp = count/patterns)
  checks   : verified (all PODEM test cubes re-simulated OK)
"""
import argparse, csv, os, statistics, sys, time
from testscope import parse_bench
from collapse import collapse_faults
from podem import run_atpg
from faultsim import FaultSim, coverage_curve

ISCAS85 = ["c432", "c499", "c880", "c1355", "c1908", "c2670", "c3540", "c5315", "c6288", "c7552"]
FEATURES = ["circuit", "fault", "site", "kind", "stuck_at", "level", "cc_act", "co",
            "scoap_diff", "c1", "o", "dp", "cop_diff"]
PODEM_COLS = ["status", "backtracks", "decisions", "implications", "cpu_us"]

def process(ckt, a):
    reps, _ = collapse_faults(ckt)
    rows = [{k: None for k in FEATURES} for _ in reps]
    verified = [True] * len(reps)
    for h in a.heuristics:
        runs = [run_atpg(ckt, reps, h, a.limit, verify=not a.no_verify, seed=a.seed) for _ in range(a.repeats)]
        for i, r in enumerate(runs[0]):
            if rows[i]["fault"] is None:
                for k in FEATURES: rows[i][k] = r[k]
            for c in PODEM_COLS: rows[i][f"{c}_{h}"] = r[c]
            if a.repeats > 1:
                rows[i][f"cpu_us_{h}"] = round(statistics.median(run[i]["cpu_us"] for run in runs), 1)
            if r.get("verified") is False: verified[i] = False
    fs = FaultSim(ckt, n_patterns=a.patterns, seed=a.seed)
    firsts = []
    for row, f in zip(rows, reps):
        cnt, first = fs.stats(f)
        row.update(rp_count=cnt, rp_first=first, rp_dp=cnt / fs.P, rp_patterns=fs.P)
        firsts.append(first)
    for row, v in zip(rows, verified): row["verified"] = v
    return rows, firsts

def summarize(ckt, rows, firsts, a, secs):
    h = a.heuristics[0]
    st = [r[f"status_{h}"] for r in rows]; bt = [r[f"backtracks_{h}"] for r in rows]
    n = len(rows)
    incons = sum(1 for r in rows if r["rp_count"] > 0 and r[f"status_{h}"] == "redundant")
    cov = coverage_curve(firsts, [a.patterns])[a.patterns]
    return {"circuit": ckt.name, "PI": len(ckt.inputs), "PO": len(ckt.outputs),
            "gates": len(ckt.gates) - len(ckt.inputs), "faults": n,
            "det": st.count("detected"), "red": st.count("redundant"), "abort": st.count("aborted"),
            "mean_bt": sum(bt) / n, "max_bt": max(bt), "bt>=10": sum(b >= 10 for b in bt) / n,
            "rand_cov": cov, "inconsistent": incons, "bad_cubes": sum(r["verified"] is False for r in rows),
            "secs": secs}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench-dir", default="benchmarks"); ap.add_argument("--out-dir", default="data")
    ap.add_argument("--circuits", default=None, help="comma-separated names (without .bench)")
    ap.add_argument("--iscas85", action="store_true", help="the ten ISCAS-85 circuits")
    ap.add_argument("--heuristics", default="first", type=lambda s: s.split(","))
    ap.add_argument("--limit", type=int, default=10000); ap.add_argument("--patterns", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--no-verify", action="store_true")
    a = ap.parse_args()
    if a.iscas85: names = ISCAS85
    elif a.circuits: names = a.circuits.split(",")
    else: names = sorted(f[:-6] for f in os.listdir(a.bench_dir) if f.endswith(".bench"))
    os.makedirs(a.out_dir, exist_ok=True)
    allrows, summ = [], []
    for nm in names:
        path = os.path.join(a.bench_dir, nm + ".bench")
        if not os.path.exists(path):
            print(f"!! {path} not found -- skipping"); continue
        t0 = time.time(); ckt = parse_bench(path)
        rows, firsts = process(ckt, a)
        out = os.path.join(a.out_dir, nm + ".csv")
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
        s = summarize(ckt, rows, firsts, a, time.time() - t0); summ.append(s); allrows += rows
        print(f"[{nm}] {s['faults']} faults in {s['secs']:.1f}s -> {out}", flush=True)
    if not allrows: return
    with open(os.path.join(a.out_dir, "all.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(allrows[0].keys())); w.writeheader(); w.writerows(allrows)
    print(f"\n{'circuit':<10}{'PI':>5}{'PO':>5}{'gates':>7}{'faults':>8}{'det':>7}{'red':>6}{'abort':>6}"
          f"{'meanBT':>8}{'maxBT':>7}{'BT>=10':>8}{'rand%':>7}{'incons':>7}{'badcube':>8}")
    for s in summ:
        print(f"{s['circuit']:<10}{s['PI']:>5}{s['PO']:>5}{s['gates']:>7}{s['faults']:>8}{s['det']:>7}{s['red']:>6}"
              f"{s['abort']:>6}{s['mean_bt']:>8.2f}{s['max_bt']:>7}{s['bt>=10']:>8.1%}{s['rand_cov']:>7.1%}"
              f"{s['inconsistent']:>7}{s['bad_cubes']:>8}")
    print(f"\ncombined dataset: {os.path.join(a.out_dir, 'all.csv')} ({len(allrows)} rows)")

if __name__ == "__main__":
    main()
