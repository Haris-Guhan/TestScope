"""
heatmap.py -- Step 6: colour heat-map of testability on the netlist.

Per circuit it draws a levelized netlist (x = logic level, y = crossing-reduced position) coloured by
  SCOAP | COP | composite index | ACTUAL PODEM backtracks | residual (composite - actual)
Every panel is a within-circuit *percentile* (red = hard), so panels are directly comparable.
A line's value = max over the collapsed faults located on it (stem + branches), for predicted and actual
alike. Lines whose faults were all collapsed away are grey. Black outline = PODEM aborted on that line.
Residual: red = index over-estimates difficulty, blue = index misses a genuinely hard line ("hidden-hard").

Inputs : benchmarks/<c>.bench, data/<c>.csv (run_all.py), results/composite_model.json (analyze.py; optional)
Outputs: heatmaps/<c>_heatmap.png, heatmaps/<c>_lines.csv, optionally <c>_<metric>.dot (+ .svg if Graphviz exists)

Usage: python heatmap.py c432 c880 [--composite rankblend|ols] [--heuristic first] [--dot]
"""
import argparse, json, os, shutil, subprocess
import numpy as np, pandas as pd
from scipy import stats
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from testscope import parse_bench
from analyze import prep, pct, pred_ols

# ---------------------------------------------------------------- layout
def levelized_layout(ckt, sweeps=10):
    levels = {}
    for n in ckt.order: levels.setdefault(ckt.level[n], []).append(n)
    ys = {}
    for L, ns in levels.items():
        for k, n in enumerate(ns): ys[n] = (k + 0.5) / len(ns)
    def respread(ns):
        ns.sort(key=lambda n: ys[n])
        for k, n in enumerate(ns): ys[n] = (k + 0.5) / len(ns)
    for _ in range(sweeps):                       # barycentre heuristic, down then up
        for L in sorted(levels):
            if L == 0: continue
            for n in levels[L]: ys[n] = np.mean([ys[s] for s in ckt.gates[n].inputs])
            respread(levels[L])
        for L in sorted(levels, reverse=True):
            for n in levels[L]:
                dst = [m for (m, _) in ckt.fanout[n]]
                if dst: ys[n] = np.mean([ys[m] for m in dst])
            respread(levels[L])
    return {n: (ckt.level[n], ys[n]) for n in ckt.order}

# ---------------------------------------------------------------- per-line table
def line_table(ckt, df, model, heuristic, composite):
    d = prep(df, heuristic)
    if composite == "ols" and model and "ols" in model:
        d["comp"] = pred_ols(model["ols"], d); label = "composite (OLS)"
    else:
        a = model["rank_blend"]["alpha"] if model else 0.5
        d["comp"] = a * pct(d.x_scoap.to_numpy()) + (1 - a) * pct(d.x_cop.to_numpy()); label = f"composite (RankBlend a={a:.2f})"
    g = d.groupby("site").agg(scoap=("x_scoap", "max"), cop=("x_cop", "max"), comp=("comp", "max"),
                              actual=("bt", "max"), n_faults=("bt", "size"),
                              aborted=("status", lambda s: (s == "aborted").any()),
                              redundant=("status", lambda s: (s == "redundant").any()))
    T = pd.DataFrame(index=ckt.order); T = T.join(g)
    T["type"] = [ckt.gates[n].type for n in T.index]; T["level"] = [ckt.level[n] for n in T.index]
    have = T.n_faults.notna()
    for c in ("scoap", "cop", "comp", "actual"):
        T[f"p_{c}"] = np.nan; T.loc[have, f"p_{c}"] = pct(T.loc[have, c].to_numpy())
    T["residual"] = T.p_comp - T.p_actual
    return T, label

# ---------------------------------------------------------------- drawing
def draw(ckt, T, pos, label, out_png, name):
    xy = np.array([pos[n] for n in T.index]); N = len(xy)
    edges = [(pos[s], pos[g]) for g in ckt.order for s in ckt.gates[g].inputs]
    size = float(np.clip(9000 / N, 2, 70))
    panels = [("p_scoap", "SCOAP (CC + CO)", "YlOrRd", (0, 1)), ("p_cop", "COP (-log2 dp)", "YlOrRd", (0, 1)),
              ("p_comp", label, "YlOrRd", (0, 1)), ("p_actual", "ACTUAL PODEM backtracks", "YlOrRd", (0, 1)),
              ("residual", "residual = composite - actual", "coolwarm", (-1, 1))]
    fig, axs = plt.subplots(2, 3, figsize=(19, 10.5)); axs = list(axs.flat)
    have_s = T.n_faults.notna(); have = have_s.to_numpy(); ab = T.aborted.fillna(False).to_numpy(bool)
    for ax, (col, title, cmap, (lo, hi)) in zip(axs[:5], panels):
        ax.add_collection(LineCollection(edges, colors="#00000018", linewidths=0.4, zorder=1))
        ax.scatter(xy[~have, 0], xy[~have, 1], s=size * 0.5, c="#d0d0d0", zorder=2, linewidths=0)
        v = T[col].to_numpy(float)
        edge = np.where(ab[have], "black", "none") if col in ("p_actual", "residual") else "none"
        sc = ax.scatter(xy[have, 0], xy[have, 1], s=size, c=v[have], cmap=cmap, vmin=lo, vmax=hi, zorder=3,
                        edgecolors=edge, linewidths=0.8)
        rho = stats.spearmanr(T.loc[have, col.replace("residual", "p_comp")], T.loc[have, "p_actual"]).statistic if col not in ("p_actual",) else np.nan
        ax.set_title(title + ("" if np.isnan(rho) or col == "residual" else f"   [node rho vs actual = {rho:.2f}]"), fontsize=10)
        ax.set_xlim(-0.5, xy[:, 0].max() + 0.5); ax.set_ylim(0, 1); ax.set_xlabel("logic level"); ax.set_yticks([])
        cb = fig.colorbar(sc, ax=ax, fraction=0.035, pad=0.01)
        cb.set_label("percentile (red = harder)" if col != "residual" else "blue: hidden-hard   red: over-estimated")
    fig.suptitle(f"{name}: {len(ckt.inputs)} PI, {len(ckt.outputs)} PO, {N - len(ckt.inputs)} gates, "
                 f"{int(have.sum())} lines with faults   (grey = faults collapsed away, black ring = PODEM aborted)", fontsize=11)
    ax6 = axs[5]
    ax6.scatter(T.loc[have_s, "p_comp"], T.loc[have_s, "p_actual"], s=8, alpha=0.4)
    ax6.plot([0, 1], [0, 1], "k--", lw=0.8); ax6.set_xlabel("composite (percentile)"); ax6.set_ylabel("actual backtracks (percentile)")
    ax6.set_title("per-line agreement (dashed = perfect)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(out_png, dpi=140); plt.close(fig)

def write_dot(ckt, T, metric, path):
    cm = plt.get_cmap("YlOrRd"); lines = [f'digraph "{ckt.name}" {{ rankdir=LR; node [style=filled, fontsize=9];']
    for n in ckt.order:
        v = T.loc[n, f"p_{metric}"]
        col = "#d0d0d0" if np.isnan(v) else matplotlib.colors.to_hex(cm(v))
        shape = "triangle" if ckt.gates[n].type == "INPUT" else ("box" if n in ckt.outputs else "ellipse")
        lines.append(f'"{n}" [label="{n}\\n{ckt.gates[n].type}", fillcolor="{col}", shape={shape}];')
    for g in ckt.order:
        for s in ckt.gates[g].inputs: lines.append(f'"{s}" -> "{g}";')
    open(path, "w").write("\n".join(lines + ["}"]))
    if shutil.which("dot"): subprocess.run(["dot", "-Tsvg", path, "-o", path[:-4] + ".svg"], check=False)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("circuits", nargs="+"); ap.add_argument("--bench-dir", default="benchmarks")
    ap.add_argument("--data-dir", default="data"); ap.add_argument("--model", default="results/composite_model.json")
    ap.add_argument("--heuristic", default="first"); ap.add_argument("--composite", default="rankblend", choices=["rankblend", "ols"])
    ap.add_argument("--out", default="heatmaps"); ap.add_argument("--dot", action="store_true", help="also export Graphviz .dot (<=600 lines)")
    ap.add_argument("--dot-metric", default="comp", choices=["scoap", "cop", "comp", "actual"])
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    model = json.load(open(a.model)) if os.path.exists(a.model) else None
    if model is None: print(f"(no {a.model}: using RankBlend alpha=0.5; run analyze.py to fit the composite)")
    for nm in a.circuits:
        ckt = parse_bench(os.path.join(a.bench_dir, nm + ".bench")); df = pd.read_csv(os.path.join(a.data_dir, nm + ".csv"), dtype={"site": str, "fault": str, "circuit": str})
        if f"backtracks_{a.heuristic}" not in df.columns: print(f"{nm}: heuristic {a.heuristic} missing"); continue
        T, label = line_table(ckt, df, model, a.heuristic, a.composite)
        png = os.path.join(a.out, f"{nm}_heatmap.png"); draw(ckt, T, levelized_layout(ckt), label, png, nm)
        T.to_csv(os.path.join(a.out, f"{nm}_lines.csv"), index_label="line")
        if a.dot and len(ckt.gates) <= 600: write_dot(ckt, T, a.dot_metric, os.path.join(a.out, f"{nm}_{a.dot_metric}.dot"))
        have = T.dropna(subset=["actual"]); hid = have.sort_values("residual").head(5); over = have.sort_values("residual").tail(5)
        print(f"[{nm}] -> {png}")
        print("  hidden-hard lines (actual >> predicted): " + ", ".join(f"{i}(res {r:+.2f}, bt {int(b)})" for i, r, b in zip(hid.index, hid.residual, hid.actual)))
        print("  over-estimated lines (predicted >> actual): " + ", ".join(f"{i}(res {r:+.2f}, bt {int(b)})" for i, r, b in zip(over.index, over.residual, over.actual)))

if __name__ == "__main__":
    main()
