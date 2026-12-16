"""
heldout_check.py -- SUPPLEMENTARY out-of-sample check of the frozen ISCAS-85 composite on other circuits (sampled faults).

The model (alpha for RankBlend, OLS coefficients) is read from a composite_model.json fitted on ISCAS-85 and is NEVER refitted.
For each held-out circuit a seeded random sample of collapsed faults is run through the neutral PODEM; we report, on detected
faults, Spearman rho and hard-fault (backtracks >= --hard-bt) ROC-AUC / precision@k / capture@20% for SCOAP, COP, RankBlend, OLS,
with a bootstrap CI (over faults) for AUC(OLS) - max(AUC(SCOAP), AUC(COP)). Descriptive only: a handful of circuits cannot support
a significance test across circuits.

Usage: python heldout_check.py --circuits s9234tc,s13207tc --sample 3000 --model results_final/composite_model.json
"""
import argparse, csv, json, os, random
import numpy as np, pandas as pd
from scipy import stats
from testscope import parse_bench, scoap, cop, fault_features
from collapse import collapse_faults
from podem import Podem
from analyze import prep, pct, pred_ols, auc, topk, sp

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--circuits", required=True); ap.add_argument("--dir", default="heldout")
    ap.add_argument("--sample", type=int, default=3000); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--limit", type=int, default=10000)
    ap.add_argument("--hard-bt", type=int, default=10); ap.add_argument("--boot", type=int, default=1000); ap.add_argument("--model", default="results_final/composite_model.json")
    ap.add_argument("--out", default="results_heldout"); a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    model = json.load(open(a.model)); alpha = model["rank_blend"]["alpha"]; rows_out = []; rng = np.random.default_rng(0)
    for c in a.circuits.split(","):
        ckt = parse_bench(os.path.join(a.dir, c + ".bench")); reps, _ = collapse_faults(ckt)
        sample = random.Random(a.seed).sample(reps, min(a.sample, len(reps))); S, C = scoap(ckt), cop(ckt); eng = Podem(ckt, "first", a.limit); rows = []
        for i, f in enumerate(sample):
            res, _ = eng.run_fault(f); r = fault_features(ckt, S, C, f); r.update({f"{k}_first": v for k, v in res.items()}); rows.append(r)
            if (i + 1) % 500 == 0: print(f"  {c}: {i + 1}/{len(sample)}", flush=True)
        df = pd.DataFrame(rows); df.to_csv(os.path.join(a.out, c + "_sample.csv"), index=False)
        d = prep(df, "first"); d["blend"] = alpha * pct(d.x_scoap.to_numpy()) + (1 - alpha) * pct(d.x_cop.to_numpy()); d["ols"] = pred_ols(model["ols"], d)
        det = d[d.status == "detected"]; y = det.bt.to_numpy(); hard = y >= a.hard_bt; P = {"SCOAP": det.x_scoap.to_numpy(), "COP": det.x_cop.to_numpy(), "RankBlend": det.blend.to_numpy(), "OLS": det.ols.to_numpy()}
        info = {"circuit": c, "gates": len(ckt.gates) - len(ckt.inputs), "collapsed": len(reps), "sampled": len(d), "detected": len(det), "redundant": int((d.status == "redundant").sum()),
                "aborted": int((d.status == "aborted").sum()), "hard": int(hard.sum()), "zero_bt_share": round(float((y == 0).mean()), 3)}
        for m, p in P.items():
            info[f"rho_{m}"] = round(float(sp(p, stats.rankdata(y))), 3)
            if 10 <= hard.sum() <= len(hard) - 10:
                info[f"auc_{m}"] = round(float(auc(p, hard)), 3); info[f"prec@k_{m}"] = round(topk(p, hard, k=int(hard.sum())) / hard.sum(), 3); info[f"cap20_{m}"] = round(topk(p, hard, frac=0.2) / hard.sum(), 3)
        if "auc_OLS" in info:
            dl = []
            for _ in range(a.boot):
                i = rng.integers(0, len(y), len(y)); h = hard[i]
                if h.sum() >= 5 and (~h).sum() >= 5: dl.append(auc(P["OLS"][i], h) - max(auc(P["SCOAP"][i], h), auc(P["COP"][i], h)))
            info["dAUC_OLS_vs_better_of"] = round(float(np.mean(dl)), 3); info["dAUC_CI95"] = f"[{np.percentile(dl, 2.5):+.3f}, {np.percentile(dl, 97.5):+.3f}]"; info["P(d>0)"] = round(float(np.mean(np.array(dl) > 0)), 3)
        rows_out.append(info); print(info, flush=True)
    keys = sorted({k for r in rows_out for k in r}, key=lambda k: list(rows_out[0]).index(k) if k in rows_out[0] else 99)
    with open(os.path.join(a.out, "heldout_summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows_out)

if __name__ == "__main__":
    main()
