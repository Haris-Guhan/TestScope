"""
analyze.py -- Steps 7-8: composite testability index + correlation study.

Input : data/all.csv from run_all.py (one row per collapsed fault, PODEM results per heuristic).
Target: PODEM backtracks (default heuristic 'first' = testability-neutral backtrace).

Predictors (all use only SCOAP/COP information, per the research hook)
  SCOAP      scoap_diff = CC(activation) + CO
  COP        cop_diff   = -log2(detection probability)
  RankAvg    mean of within-circuit percentile ranks of SCOAP and COP        (no fitting)
  RankBlend  alpha*rank(SCOAP) + (1-alpha)*rank(COP), alpha fitted           (1 parameter)  <- default primary
  OLS        weighted linear model on log1p(backtracks); features: log1p(CC_act), log1p(CO),
             -log2 P(activation), -log2 O                                    (5 parameters)
  GBM        gradient-boosted trees on the same features (non-linear upper bound)

All fitted predictors are evaluated LEAVE-ONE-BENCHMARK-OUT: the circuit being scored is never in
the training set (circuits get equal weight, so big circuits do not dominate).

Metrics: per-circuit Spearman rho and Kendall tau-b vs backtracks with bootstrap CIs (over faults),
paired bootstrap of rho(composite) - rho(SCOAP|COP), Wilcoxon across circuits, and hard-fault
classification (ROC-AUC, precision@k, capture@20%).

Usage: python analyze.py [--data data/all.csv] [--heuristic first] [--primary RankBlend]
                         [--subset detected] [--hard-bt 10] [--boot 1000] [--out results]
"""
import argparse, json, os, sys, warnings
import numpy as np, pandas as pd
from scipy import stats
warnings.filterwarnings("ignore", category=RuntimeWarning)

CAP, BIG = 60.0, 1e6
GRID = np.round(np.linspace(0, 1, 21), 2)
METHODS = ["SCOAP", "COP", "RankAvg", "RankBlend", "HybridAO", "HybridOA", "MaxRank", "GeoRank", "OLS", "Logit", "GBM"]
SUBSETS = {"detected": lambda d: d[d.status == "detected"],
           "detected+redundant": lambda d: d[d.status.isin(["detected", "redundant"])],
           "all (aborted counted at limit)": lambda d: d}

# ----------------------------------------------------------------------------- data
def prep(df, heuristic, target="backtracks"):
    d = df.copy()
    d["bt"], d["status"] = d[f"{target}_{heuristic}"], d[f"status_{heuristic}"]
    cap = lambda x, c: np.minimum(np.nan_to_num(np.asarray(x, float), nan=c, posinf=c), c)
    act = np.where(d.stuck_at == 0, d.c1, 1 - d.c1)
    d["x_scoap"] = np.log1p(cap(d.scoap_diff, BIG))
    d["x_cop"] = cap(d.cop_diff, CAP)
    d["x_cca"] = np.log1p(cap(d.cc_act, BIG)); d["x_co"] = np.log1p(cap(d.co, BIG))
    d["x_cact"] = cap(-np.log2(np.maximum(act, 1e-300)), CAP)
    d["x_cobs"] = cap(-np.log2(np.maximum(d.o.to_numpy(float), 1e-300)), CAP)
    d["y"] = np.log1p(d.bt)
    return d

def pct(x): return stats.rankdata(x) / len(x)

def sp(a, ry):
    if np.ptp(a) == 0 or np.ptp(ry) == 0: return np.nan
    return np.corrcoef(stats.rankdata(a), ry)[0, 1]

def kendall(a, y):
    if np.ptp(a) == 0 or np.ptp(y) == 0: return np.nan
    return stats.kendalltau(a, y).statistic

# ----------------------------------------------------------------------------- models
def alpha_scores(groups, colA="x_scoap", colB="x_cop"):
    """S[c][k] = Spearman of alpha*rank(colA) + (1-alpha)*rank(colB) with alpha=GRID[k] on circuit c."""
    S = {}
    for c, g in groups.items():
        ra, rb, ry = pct(g[colA].to_numpy()), pct(g[colB].to_numpy()), stats.rankdata(g.bt.to_numpy())
        S[c] = np.array([sp(a * ra + (1 - a) * rb, ry) for a in GRID])
    return S

def best_alpha(S, circuits):
    m = np.nanmean(np.vstack([S[c] for c in circuits]), axis=0)
    best = np.nanmax(m)
    cands = GRID[np.isclose(m, best)]
    return float(cands[np.argmin(np.abs(cands - 0.5))]), m

def feats(extra): return ["x_cca", "x_co", "x_cact", "x_cobs"] + (["level"] if extra else [])

def weights(d): return 1.0 / d.groupby("circuit")["circuit"].transform("size").to_numpy()

def fit_ols(train, F):
    X = train[F].to_numpy(float); mu, sd = X.mean(0), X.std(0) + 1e-9
    A = np.hstack([np.ones((len(X), 1)), (X - mu) / sd]); w = np.sqrt(weights(train))
    beta = np.linalg.lstsq(A * w[:, None], train.y.to_numpy() * w, rcond=None)[0]
    return {"features": F, "mean": mu.tolist(), "std": sd.tolist(), "intercept": float(beta[0]), "coef": beta[1:].tolist()}

def pred_ols(m, test):
    X = (test[m["features"]].to_numpy(float) - np.array(m["mean"])) / np.array(m["std"])
    return m["intercept"] + X @ np.array(m["coef"])

def fit_gbm(train, F):
    from sklearn.ensemble import GradientBoostingRegressor
    g = GradientBoostingRegressor(n_estimators=150, max_depth=3, learning_rate=0.05, subsample=0.8, random_state=0)
    return g.fit(train[F].to_numpy(float), train.y.to_numpy(), sample_weight=weights(train))

def hard_col(d, args):
    if args.target == "backtracks": return d.bt >= args.hard_bt
    return d.groupby("circuit")["bt"].transform(lambda s: s >= np.quantile(s, args.hard_quantile))

def fit_logit(train, F):
    from sklearn.linear_model import LogisticRegression
    X = train[F].to_numpy(float); mu, sd = X.mean(0), X.std(0) + 1e-9; yb = train["_hard"].to_numpy(bool)
    if yb.sum() == 0 or yb.all(): return None
    m = LogisticRegression(C=1.0, max_iter=2000).fit((X - mu) / sd, yb, sample_weight=weights(train))
    return lambda test: m.decision_function((test[F].to_numpy(float) - mu) / sd)

# Candidate composites (ALL fixed before evaluation; every one is reported):
#   RankAvg   0.5*rank(SCOAP)+0.5*rank(COP)                      RankBlend a*rank(SCOAP)+(1-a)*rank(COP)
#   HybridAO  a*rank(SCOAP activation)+(1-a)*rank(COP observability)
#   HybridOA  a*rank(COP activation)+(1-a)*rank(SCOAP observability)
#   MaxRank   max(rank SCOAP, rank COP)  ("hard if either says hard")   GeoRank sqrt(rank SCOAP * rank COP) ("both agree")
#   OLS       weighted linear model on log1p(effort)                 Logit  logistic model of "hard fault" (same 4 features)
#   GBM       gradient-boosted trees (upper bound)
PAIRS = {"RankBlend": ("x_scoap", "x_cop"), "HybridAO": ("x_cca", "x_cobs"), "HybridOA": ("x_cact", "x_co")}

def predict_all(d, usable, extra, use_gbm, args):
    d = d.assign(_hard=hard_col(d, args))
    groups = {c: d[d.circuit == c] for c in usable}
    Ss = {k: alpha_scores(groups, *cols) for k, cols in PAIRS.items()}; S = Ss["RankBlend"]
    F = feats(extra); out, alphas, more = {}, {}, {}
    for t in usable:
        test, others = groups[t], [c for c in usable if c != t]
        train = d[d.circuit.isin(others)]
        al = {k: best_alpha(Ss[k], others)[0] for k in PAIRS}; alphas[t] = al["RankBlend"]; more[t] = al
        r = lambda col: pct(test[col].to_numpy())
        rs, rc = r("x_scoap"), r("x_cop")
        p = {"SCOAP": test.x_scoap.to_numpy(), "COP": test.x_cop.to_numpy(),
             "RankAvg": 0.5 * rs + 0.5 * rc, "RankBlend": al["RankBlend"] * rs + (1 - al["RankBlend"]) * rc,
             "HybridAO": al["HybridAO"] * r("x_cca") + (1 - al["HybridAO"]) * r("x_cobs"),
             "HybridOA": al["HybridOA"] * r("x_cact") + (1 - al["HybridOA"]) * r("x_co"),
             "MaxRank": np.maximum(rs, rc), "GeoRank": np.sqrt(rs * rc),
             "OLS": pred_ols(fit_ols(train, F), test)}
        lg = fit_logit(train, F); p["Logit"] = lg(test) if lg else np.zeros(len(test))
        if use_gbm: p["GBM"] = fit_gbm(train, F).predict(test[F].to_numpy(float))
        out[t] = p
    return groups, out, alphas, S, more

# ----------------------------------------------------------------------------- metrics
def auc(pred, hard):
    r = stats.rankdata(pred); npos, nneg = hard.sum(), (~hard).sum()
    return (r[hard].sum() - npos * (npos + 1) / 2) / (npos * nneg)

def topk(pred, hard, frac=None, k=None, seed=0):
    n = len(pred); k = k if k is not None else int(np.ceil(frac * n))
    order = np.lexsort((np.random.default_rng(seed).random(n), -pred))     # random tie-break
    return hard[order[:k]].sum()

def boot_ci(pred_by, bt, primary, B, seed=0):
    rng, n = np.random.default_rng(seed), len(bt); R = {m: [] for m in ("SCOAP", "COP", primary)}
    for _ in range(B):
        i = rng.integers(0, n, n); yi = bt[i]
        if np.ptp(yi) == 0: continue
        ry = stats.rankdata(yi)
        for m in R: R[m].append(sp(pred_by[m][i], ry))
    R = {m: np.array(v) for m, v in R.items()}
    ci = lambda v: (np.nanpercentile(v, 2.5), np.nanpercentile(v, 97.5))
    return {"ci": {m: ci(v) for m, v in R.items()},
            "d_scoap": R[primary] - R["SCOAP"], "d_cop": R[primary] - R["COP"]}


# ----------------------------------------------------------------------------- significance
def holm(ps):
    ps = np.asarray(ps, float); order = np.argsort(ps); m = len(ps); adj = np.empty(m); run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * ps[i]); adj[i] = min(1.0, run)
    return adj

def loo_best(tab, base=("SCOAP", "COP")):
    """Baseline that is NOT cherry-picked per circuit: pick SCOAP or COP using the OTHER circuits only."""
    out = {}
    for c in tab.index:
        pick = tab.drop(index=c)[list(base)].mean().idxmax(); out[c] = tab.loc[c, pick]
    return pd.Series(out)

def sig_table(tab, methods, metric):
    bs, rows = loo_best(tab), []
    for m in methods[2:]:
        for bname, bser in (("SCOAP", tab["SCOAP"]), ("COP", tab["COP"]), ("BestSingle(LOO)", bs)):
            d = (tab[m] - bser).dropna()
            try: p = stats.wilcoxon(d).pvalue if np.any(d != 0) else np.nan
            except ValueError: p = np.nan
            rows.append({"method": m, "vs": bname, "mean_delta": d.mean(), "circuits_better": f"{int((d > 0).sum())}/{len(d)}", "p": p})
    df = pd.DataFrame(rows); df["p_holm"] = holm(df.p.fillna(1.0).to_numpy())
    lines = [f"  {'method':<10}{'vs':<17}{'mean d' + metric:>12}{'better in':>11}{'Wilcoxon p':>12}{'Holm p':>9}"]
    for r in df.itertuples():
        pv = "   identical" if np.isnan(r.p) else f"{r.p:>12.4f}"
        ph = "" if np.isnan(r.p) else f"{r.p_holm:>9.4f}"
        lines.append(f"  {r.method:<10}{r.vs:<17}{r.mean_delta:>+12.3f}{r.circuits_better:>11}{pv}{ph}")
    return "\n".join(lines), df

def hard_cluster_boot(res, B, seed=0):
    """Two-level bootstrap (resample circuits, then faults within a circuit) of mean delta-AUC."""
    methods = res["methods"]; circuits = list(res["H"].circuit.unique())
    data = {c: (res["hard"][c], res["preds"][c]) for c in circuits}
    rng = np.random.default_rng(seed); out = {m: {"SCOAP": [], "COP": [], "better-of": []} for m in methods[2:]}
    for _ in range(B):
        per = []
        for c in rng.choice(circuits, len(circuits)):
            hard, P = data[c]; i = rng.integers(0, len(hard), len(hard)); h = hard[i]
            if h.sum() < 5 or (~h).sum() < 5: continue
            per.append({m: auc(P[m][i], h) for m in methods})
        if not per: continue
        mean = pd.DataFrame(per).mean()
        for m in methods[2:]:
            out[m]["SCOAP"].append(mean[m] - mean["SCOAP"]); out[m]["COP"].append(mean[m] - mean["COP"])
            out[m]["better-of"].append(mean[m] - max(mean["SCOAP"], mean["COP"]))
    lines = [f"  {'method':<10}{'vs':<11}{'mean dAUC':>11}{'95% CI':>20}{'P(d>0)':>9}"]
    for m in methods[2:]:
        for b in ("SCOAP", "COP", "better-of"):
            v = np.array(out[m][b]); lo, hi = np.percentile(v, [2.5, 97.5])
            lines.append(f"  {m:<10}{b:<11}{v.mean():>+11.3f}   [{lo:+.3f}, {hi:+.3f}]{(v > 0).mean():>9.2f}")
    return "\n".join(lines)

# ----------------------------------------------------------------------------- report
def run(d, args, name, verbose=True):
    counts = d.groupby("circuit").agg(n=("bt", "size"), v=("bt", lambda s: s.nunique()))
    usable = [c for c in counts.index if counts.n[c] >= 30 and counts.v[c] > 1]
    skipped = [c for c in counts.index if c not in usable]
    if len(usable) < 3:
        print(f"[{name}] need >= 3 circuits with varying backtracks (have {len(usable)}); skipped: {skipped}")
        return None
    d = d[d.circuit.isin(usable)]
    if args.frozen:                                   # confirmatory mode: NO refitting on these circuits
        model = json.load(open(args.frozen)); a = model["rank_blend"]["alpha"]
        groups = {c: d[d.circuit == c] for c in usable}; preds, alphas, S = {}, {}, {}
        for c, g in groups.items():
            rs, rc = pct(g.x_scoap.to_numpy()), pct(g.x_cop.to_numpy())
            preds[c] = {"SCOAP": g.x_scoap.to_numpy(), "COP": g.x_cop.to_numpy(), "RankAvg": 0.5 * rs + 0.5 * rc,
                        "RankBlend": a * rs + (1 - a) * rc, "OLS": pred_ols(model["ols"], g)}
            alphas[c] = a
        more = {}
    else:
        groups, preds, alphas, S, more = predict_all(d, usable, args.extra_level, args.gbm, args)
    methods = [m for m in METHODS if m in next(iter(preds.values()))]
    rows, hard_rows, boots, hard_by = [], [], {}, {}
    for c in usable:
        g, y = groups[c], groups[c].bt.to_numpy(); ry = stats.rankdata(y)
        for m in methods:
            rows.append({"circuit": c, "n": len(g), "method": m, "rho": sp(preds[c][m], ry),
                         "tau": kendall(preds[c][m], y)})
        if args.boot:
            boots[c] = boot_ci(preds[c], y, args.primary, args.boot)
        hard = (y >= args.hard_bt) if args.target == "backtracks" else (y >= np.quantile(y, args.hard_quantile))
        hard_by[c] = hard
        if hard.sum() >= 10 and (~hard).sum() >= 10:
            for m in methods:
                hard_rows.append({"circuit": c, "method": m, "n_hard": int(hard.sum()),
                                  "auc": auc(preds[c][m], hard),
                                  "prec@k": topk(preds[c][m], hard, k=int(hard.sum())) / hard.sum(),
                                  "capture@20%": topk(preds[c][m], hard, frac=0.2) / hard.sum()})
    R = pd.DataFrame(rows); H = pd.DataFrame(hard_rows)
    res = {"R": R, "H": H, "boots": boots, "alphas": alphas, "usable": usable, "skipped": skipped,
           "methods": methods, "more": more, "S": S, "groups": groups, "preds": preds, "d": d, "hard": hard_by}
    return res

def report(res, args, name):
    R, H, boots, methods, P = res["R"], res["H"], res["boots"], res["methods"], args.primary
    out = []; p = out.append
    p(f"\n=== {name} | heuristic={args.heuristic} | target={args.target} | primary composite={P}" + (f" | FROZEN model {args.frozen}" if args.frozen else "") + " ===")
    p(f"circuits used: {len(res['usable'])}" + (f"  (skipped, too few/constant backtracks: {res['skipped']})" if res['skipped'] else ""))
    W = R.pivot(index="circuit", columns="method", values="rho")[methods]
    T = R.pivot(index="circuit", columns="method", values="tau")[methods]
    n = R.groupby("circuit")["n"].first()
    p(f"\nSpearman rho vs PODEM {args.target} (leave-one-benchmark-out for fitted methods)")
    p(f"{'circuit':<11}{'n':>7}" + "".join(f"{m:>11}" for m in methods) + f"{'alpha*':>8}" + (f"   {P} 95% CI" if boots else ""))
    for c in W.index:
        ci = boots.get(c, {}).get("ci", {}).get(P)
        p(f"{c:<11}{n[c]:>7}" + "".join(f"{W.loc[c, m]:>11.3f}" for m in methods) + f"{res['alphas'][c]:>8.2f}"
          + (f"   [{ci[0]:.3f}, {ci[1]:.3f}]" if ci else ""))
    p(f"{'MEAN':<11}{'':>7}" + "".join(f"{W[m].mean():>11.3f}" for m in methods))
    p("\nKendall tau-b (mean over circuits): " + "  ".join(f"{m} {T[m].mean():.3f}" for m in methods))
    base = W[["SCOAP", "COP"]].max(axis=1)
    p(f"\n{P} vs best single measure: composite wins on {(W[P] > base).sum()}/{len(W)} circuits "
      f"(beats SCOAP on {(W[P] > W.SCOAP).sum()}, beats COP on {(W[P] > W.COP).sum()})")
    for other in ("SCOAP", "COP"):
        dlt = (W[P] - W[other]).dropna()
        try: pv = stats.wilcoxon(dlt).pvalue
        except ValueError: pv = np.nan
        extra = ""
        if boots:
            pooled = np.concatenate([b["d_scoap" if other == "SCOAP" else "d_cop"] for b in boots.values()])
            extra = f"   per-circuit bootstrap: composite better in {np.mean([np.mean(b['d_scoap' if other=='SCOAP' else 'd_cop']>0) for b in boots.values()]):.0%} of resamples (avg)"
        p(f"  Wilcoxon {P} vs {other}: mean delta rho = {dlt.mean():+.3f}, p = {pv:.4f} (n={len(dlt)} circuits){extra}")
    if boots:
        p(f"\nPer-circuit paired bootstrap, delta rho = rho({P}) - rho(.), 95% CI:")
        for c in W.index:
            b = boots[c]; l1, h1 = np.nanpercentile(b["d_scoap"], [2.5, 97.5]); l2, h2 = np.nanpercentile(b["d_cop"], [2.5, 97.5])
            p(f"  {c:<11} vs SCOAP [{l1:+.3f}, {h1:+.3f}]   vs COP [{l2:+.3f}, {h2:+.3f}]")
    p("\nSignificance of every fitted method vs the single measures: Spearman rho (Wilcoxon signed-rank across circuits;")
    p("Holm-corrected over all comparisons; BestSingle(LOO) picks SCOAP or COP using the other circuits only)")
    txt_r, df_r = sig_table(W, methods, "rho"); p(txt_r); df_a = None
    if len(H):
        p(f"\nHard-fault classification (hard = " + (f"backtracks >= {args.hard_bt}" if args.target == "backtracks" else f"top {1-args.hard_quantile:.0%} of {args.target} within circuit") + "); mean over circuits with >=10 hard & non-hard faults")
        Hm = H.groupby("method")[["auc", "prec@k", "capture@20%"]].mean().loc[methods]
        p(Hm.round(3).to_string())
        p(f"(circuits included: {H.circuit.nunique()}; precision@k uses k = number of hard faults)")
        A = H.pivot(index="circuit", columns="method", values="auc")[methods]
        p("\nSignificance on hard-fault ROC-AUC (Wilcoxon across circuits, Holm-corrected):")
        txt_a, df_a = sig_table(A, methods, "AUC"); p(txt_a)
        p(f"  (n = {len(A)} circuits: the smallest possible two-sided Wilcoxon p is {2 / 2 ** len(A):.4f} before correction)")
        if args.boot:
            p(f"\nCluster bootstrap (circuits, then faults; B={args.boot}) of mean delta-AUC; 'better-of' = max(SCOAP, COP) in the same resample (conservative):")
            p(hard_cluster_boot(res, args.boot))
    else:
        p(f"\nHard-fault classification skipped: no circuit has >=10 faults with backtracks >= {args.hard_bt}")
    if res["more"]:
        am = pd.DataFrame(res["more"]).T.mean().round(2).to_dict()
        p("\nMean fitted blend weight on the first-named component across folds: " + ", ".join(f"{k} {v}" for k, v in am.items())
          + "  (RankBlend: SCOAP; HybridAO: SCOAP activation; HybridOA: COP activation)")
    lb = pd.DataFrame({"mean rho": W.mean()})
    sel = lambda df: df[df.vs == "BestSingle(LOO)"].set_index("method")
    lb["rho Holm p vs best"] = sel(df_r)["p_holm"]; lb["rho better in"] = sel(df_r)["circuits_better"]
    if df_a is not None:
        lb["mean AUC"] = A.mean(); lb["AUC Holm p vs best"] = sel(df_a)["p_holm"]; lb["AUC better in"] = sel(df_a)["circuits_better"]
    p(f"\nLEADERBOARD ({len(methods) - 2} composites, all specified before this run; 'best' = BestSingle(LOO); Holm over all comparisons):")
    p(lb.round(3).to_string())
    return "\n".join(out), W

def full_model(d, usable, args):
    groups = {c: d[d.circuit == c] for c in usable}
    S = alpha_scores(groups); a, m = best_alpha(S, usable)
    F = feats(args.extra_level)
    return {"description": "Composite testability index models fitted on ALL listed circuits (final deployable fit; "
                           "use leave-one-benchmark-out numbers from analyze.py for performance claims).",
            "heuristic": args.heuristic, "subset": args.subset, "circuits": usable,
            "caps": {"cop_diff": CAP, "scoap_diff": BIG},
            "rank_blend": {"alpha": a, "formula": "alpha*pct_rank(log1p(scoap_diff)) + (1-alpha)*pct_rank(cop_diff), "
                           "percentile ranks computed within the circuit being analysed",
                           "mean_spearman_by_alpha": dict(zip(map(str, GRID), np.round(m, 4).tolist()))},
            "ols": fit_ols(pd.concat(groups.values()), F)}

def plots(res, args, outdir):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    R, P, methods = res["R"], args.primary, res["methods"]
    W = R.pivot(index="circuit", columns="method", values="rho")
    fig, ax = plt.subplots(figsize=(max(6, 1.0 * len(W) + 2), 4))
    shown = ["SCOAP", "COP", P]; wd = 0.8 / len(shown); x = np.arange(len(W))
    for k, m in enumerate(shown): ax.bar(x + k * wd, W[m], wd, label=m)
    ax.set_xticks(x + wd); ax.set_xticklabels(W.index, rotation=45, ha="right"); ax.set_ylabel(f"Spearman rho vs PODEM {args.target}")
    ax.legend(); ax.axhline(0, color="k", lw=0.5); fig.tight_layout(); fig.savefig(os.path.join(outdir, "rho_by_circuit.png"), dpi=150); plt.close(fig)
    cs = res["usable"]; cols = min(3, len(cs)); rows = int(np.ceil(len(cs) / cols))
    fig, axs = plt.subplots(rows, cols, figsize=(4.2 * cols, 3.4 * rows), squeeze=False)
    for ax, c in zip(axs.flat, cs):
        g, pr = res["groups"][c], res["preds"][c][P]
        ax.scatter(pct(pr), g.bt, s=3, alpha=0.25); ax.set_yscale("symlog"); ax.set_title(f"{c}  (rho={W.loc[c, P]:.2f})", fontsize=9)
        ax.set_xlabel(f"{P} (percentile)"); ax.set_ylabel(f"PODEM {args.target}")
    for ax in list(axs.flat)[len(cs):]: ax.axis("off")
    fig.tight_layout(); fig.savefig(os.path.join(outdir, "scatter_composite_vs_backtracks.png"), dpi=150); plt.close(fig)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/all.csv"); ap.add_argument("--out", default="results")
    ap.add_argument("--heuristic", default="first"); ap.add_argument("--primary", default="RankBlend", choices=METHODS[2:])
    ap.add_argument("--subset", default="detected", choices=list(SUBSETS)); ap.add_argument("--hard-bt", type=int, default=10)
    ap.add_argument("--target", default="backtracks", choices=["backtracks", "decisions", "implications", "cpu_us"],
                    help="effort metric to predict (the research hook uses backtracks; others are secondary)")
    ap.add_argument("--hard-quantile", type=float, default=0.9, help="hard = top (1-q) of the target within a circuit (non-backtrack targets)")
    ap.add_argument("--boot", type=int, default=1000, help="bootstrap resamples (0 = skip)")
    ap.add_argument("--no-gbm", dest="gbm", action="store_false"); ap.add_argument("--extra-level", action="store_true",
                    help="add logic level as an extra feature to OLS/GBM (goes beyond SCOAP/COP; report separately)")
    ap.add_argument("--no-plots", action="store_true")
    ap.add_argument("--frozen-model", dest="frozen", default=None,
                    help="confirmatory mode: evaluate a composite_model.json fitted elsewhere (e.g. on ISCAS-85) with NO refitting")
    args = ap.parse_args()
    if args.frozen: args.gbm = False
    if args.primary == "GBM" and not args.gbm: ap.error("--primary GBM needs GBM enabled")
    df = pd.read_csv(args.data)
    if f"{args.target}_{args.heuristic}" not in df.columns:
        sys.exit(f"heuristic '{args.heuristic}' not in {args.data}; rerun run_all.py with --heuristics {args.heuristic}")
    os.makedirs(args.out, exist_ok=True)
    d = prep(df, args.heuristic, args.target)
    print(f"{len(d)} faults, {d.circuit.nunique()} circuits; status counts: {d.status.value_counts().to_dict()}")
    texts, sens = [], {}
    res = None
    for name, f in SUBSETS.items():
        r = run(f(d), args, name)
        if r is None: continue
        txt, W = report(r, args, name) if name == args.subset else (None, r["R"].pivot(index="circuit", columns="method", values="rho"))
        sens[name] = W[["SCOAP", "COP", args.primary]].mean()
        if name == args.subset:
            res = r; texts.append(txt); print(txt)
    if res is None: return
    if len(sens) > 1:
        s = pd.DataFrame(sens).T.round(3)
        t = "\nSensitivity: mean Spearman rho by fault subset\n" + s.to_string(); texts.append(t); print(t)
    res["R"].to_csv(os.path.join(args.out, "per_circuit_correlations.csv"), index=False)
    if len(res["H"]): res["H"].to_csv(os.path.join(args.out, "hard_fault_metrics.csv"), index=False)
    if not args.frozen:                               # never overwrite a frozen model
        model = full_model(res["d"], res["usable"], args)
        json.dump(model, open(os.path.join(args.out, "composite_model.json"), "w"), indent=2)
    open(os.path.join(args.out, "summary.txt"), "w").write("\n".join(texts))
    if not args.no_plots: plots(res, args, args.out)
    if args.frozen: print(f"\nfrozen model {args.frozen} evaluated without refitting; files written to {args.out}/")
    else: print(f"\nfull-data fit: alpha = {model['rank_blend']['alpha']:.2f} (weight on SCOAP rank); files written to {args.out}/")

if __name__ == "__main__":
    main()
