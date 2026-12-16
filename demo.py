"""
demo.py -- one-command live demo of the whole TestScope flow (about 1 minute).
  1. c17 by hand: SCOAP/COP table, one fault, PODEM test vector, good-vs-faulty simulation (detected at which output)
  2. c432 end to end: PODEM on every collapsed fault, random-pattern simulation, rank correlations, heat-map + CSV in demo_output/
Usage: python demo.py [--fault 11/sa1] [--limit 300]
"""
import argparse, os, shutil
from testscope import parse_bench, scoap, cop, fault_features, fault_label, simulate
from collapse import collapse_faults
from podem import Podem, X
import testscope_app as app

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fault", default="11/sa1"); ap.add_argument("--limit", type=int, default=300)
    ap.add_argument("--circuit", default="c432"); a = ap.parse_args(); os.makedirs("demo_output", exist_ok=True)
    print("=== 1. c17, checked by hand ===")
    ckt = parse_bench("benchmarks/c17.bench"); S, C = scoap(ckt), cop(ckt); reps, _ = collapse_faults(ckt)
    print(f"{'line':<5}{'gate':<6}{'CC0':>4}{'CC1':>4}{'CO':>4}{'C1':>7}{'O':>7}")
    for n in ckt.order:
        print(f"{n:<5}{ckt.gates[n].type:<6}{S['cc0'][n]:>4}{S['cc1'][n]:>4}{S['co'][n]:>4}{C['c1'][n]:>7.3f}{C['o'][n]:>7.3f}")
    print(f"collapsed stuck-at faults: {len(reps)} (34 before collapsing; Atalanta also reports 22)")
    f = next((x for x in reps if fault_label(x) == a.fault), reps[0]); ft = fault_features(ckt, S, C, f)
    print(f"\nfault {fault_label(f)}: SCOAP difficulty {ft['scoap_diff']}, COP detection probability {ft['dp']:.4f}")
    res, cube = Podem(ckt, "first", 1000).run_fault(f)
    print(f"PODEM: {res['status']}, {res['decisions']} decisions, {res['backtracks']} backtracks; test cube " + " ".join(f"{n}={'X' if v == X else v}" for n, v in cube.items()))
    vec = {n: (0 if v == X else v) for n, v in cube.items()}; good, bad = simulate(ckt, vec), simulate(ckt, vec, f)
    diff = [o for o in ckt.outputs if good[o] != bad[o]]
    print("fault-free outputs:", {o: good[o] for o in ckt.outputs}, "| faulty outputs:", {o: bad[o] for o in ckt.outputs}, "->", "DETECTED at output " + ", ".join(diff) if diff else "NOT detected")
    print(f"\n=== 2. {a.circuit} end to end (backtrack limit {a.limit}) ===")
    app.run_job(f"benchmarks/{a.circuit}.bench", a.circuit, "first", a.limit, 3000); R = app.JOB["result"]
    if app.JOB["state"] == "error": raise SystemExit(app.JOB["msg"])
    print(f"{R['faults']} collapsed faults: {R['status']}; mean backtracks {R['mean_backtracks']}, max {R['max_backtracks']}, {100 * R['zero_backtrack_share']:.0f}% need zero backtracks")
    print("Spearman rho vs PODEM backtracks:", R["spearman_vs_backtracks"])
    print("hardest faults:", ", ".join(f"{t['fault']} ({t['backtracks']} bt)" for t in R["top"][:5]))
    shutil.copy(app.JOB["png"], f"demo_output/{a.circuit}_heatmap.png"); shutil.copy(app.JOB["csv"], f"demo_output/{a.circuit}_faults.csv")
    print(f"saved demo_output/{a.circuit}_heatmap.png and demo_output/{a.circuit}_faults.csv")

if __name__ == "__main__":
    main()
