"""
testscope_app.py -- TestScope GUI: one command, opens in your browser. Standard library + the packages in requirements.txt.

    python testscope_app.py            # then use the page that opens (http://127.0.0.1:8765)
    python testscope_app.py --port 9000 --no-browser

Pick a bundled benchmark or upload any ISCAS .bench file, choose the PODEM backtrace heuristic, backtrack limit and number of
random patterns, press Run. You get fault statistics, SCOAP/COP/composite rank correlation with PODEM backtracks, the hardest
faults, the netlist heat-map and a CSV download.
"""
import argparse, glob, json, os, tempfile, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np, pandas as pd
from scipy import stats
from testscope import parse_bench, scoap, cop, fault_features
from collapse import collapse_faults
from podem import Podem
from faultsim import FaultSim
from analyze import prep, pct
from heatmap import line_table, levelized_layout, draw

HERE = os.path.dirname(os.path.abspath(__file__)); WORK = tempfile.mkdtemp(prefix="testscope_")
JOB = {"state": "idle", "done": 0, "total": 0, "msg": "", "result": None, "png": None, "csv": None}

def load_model():
    for p in ("results_final/composite_model.json", "results/composite_model.json"):
        if os.path.exists(os.path.join(HERE, p)): return json.load(open(os.path.join(HERE, p)))
    return None

def run_job(path, name, h, limit, patterns):
    try:
        JOB.update(state="running", done=0, msg="parsing and collapsing faults", result=None)
        ckt = parse_bench(path, name); reps, _ = collapse_faults(ckt); S, C = scoap(ckt), cop(ckt)
        eng, rows = Podem(ckt, h, limit), []; JOB.update(total=len(reps), msg="running PODEM")
        for i, f in enumerate(reps):
            res, _ = eng.run_fault(f); r = fault_features(ckt, S, C, f); r.update({f"{k}_{h}": v for k, v in res.items()}); rows.append(r); JOB["done"] = i + 1
        JOB["msg"] = "fault simulation, statistics, heat-map"; fs = FaultSim(ckt, n_patterns=patterns)
        for r, f in zip(rows, reps): r["rp_count"] = fs.stats(f)[0]
        df = pd.DataFrame(rows); d = prep(df, h); model = load_model(); a = model["rank_blend"]["alpha"] if model else 0.5
        det = d[d.status == "detected"]; d["comp"] = a * pct(d.x_scoap.to_numpy()) + (1 - a) * pct(d.x_cop.to_numpy()); det = d.loc[det.index]
        corr = {k: (round(float(stats.spearmanr(det[c], det.bt).statistic), 3) if det.bt.nunique() > 1 else None) for k, c in (("SCOAP", "x_scoap"), ("COP", "x_cop"), ("Composite (RankBlend)", "comp"))}
        T, label = line_table(ckt, df, model, h, "rankblend"); png = os.path.join(WORK, "heatmap.png"); draw(ckt, T, levelized_layout(ckt), label, png, name)
        csv = os.path.join(WORK, "faults.csv"); df.to_csv(csv, index=False)
        top = d.sort_values(["bt", "scoap_diff"], ascending=False).head(20)
        JOB["result"] = {"circuit": name, "inputs": len(ckt.inputs), "outputs": len(ckt.outputs), "gates": len(ckt.gates) - len(ckt.inputs), "faults": len(d),
                         "status": d.status.value_counts().to_dict(), "mean_backtracks": round(float(d.bt.mean()), 2), "max_backtracks": int(d.bt.max()),
                         "zero_backtrack_share": round(float((d.bt == 0).mean()), 3), "spearman_vs_backtracks": corr, "alpha": a,
                         "top": [{"fault": r.fault, "status": r.status, "backtracks": int(r.bt), "scoap": int(r.scoap_diff) if np.isfinite(r.scoap_diff) else None,
                                  "cop": round(float(r.cop_diff), 2) if np.isfinite(r.cop_diff) else None} for r in top.itertuples()]}
        JOB.update(state="done", png=png, csv=csv, msg="finished")
    except Exception as e:
        JOB.update(state="error", msg=f"{type(e).__name__}: {e}")

PAGE = """<!doctype html><meta charset=utf-8><title>TestScope</title><style>
body{font:15px Calibri,Arial,sans-serif;margin:0;background:#f3f6f9;color:#1b2a41}header{background:#1b2a41;color:#fff;padding:14px 24px}main{padding:18px 24px;max-width:1100px}
.card{background:#fff;border:1px solid #d5dbe1;border-radius:6px;padding:14px 16px;margin-bottom:14px}label{margin-right:14px}button{background:#0c7c8c;color:#fff;border:0;padding:8px 18px;border-radius:4px;font-size:15px;cursor:pointer}
button:disabled{background:#9aa}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #e3e7eb;padding:4px 8px;text-align:left}th{background:#e8f1f3}
#bar{height:10px;background:#dde;border-radius:5px;overflow:hidden}#fill{height:100%;width:0;background:#0c7c8c}img{max-width:100%}</style>
<header><b style="font-size:20px">TestScope</b> &nbsp; SCOAP / COP testability vs. PODEM effort</header><main>
<div class=card><label>Benchmark <select id=bm></select></label><label>or upload .bench <input type=file id=up accept=".bench,.txt"></label><br><br>
<label>Backtrace <select id=h><option>first</option><option>random</option><option>scoap</option></select></label>
<label>Backtrack limit <input id=lim type=number value=1000 min=10 style="width:80px"></label>
<label>Random patterns <input id=pat type=number value=5000 min=100 style="width:80px"></label> <button id=go>Run</button>
<p id=msg></p><div id=bar><div id=fill></div></div></div><div id=out></div></main><script>
const $=i=>document.getElementById(i);let upText=null,upName=null;
fetch('/api/circuits').then(r=>r.json()).then(l=>{$('bm').innerHTML=l.map(c=>`<option>${c}</option>`).join('');$('bm').value=l.includes('c432')?'c432':l[0]});
$('up').onchange=e=>{const f=e.target.files[0];if(!f)return upText=null;upName=f.name.replace(/\\.[^.]*$/,'');f.text().then(t=>upText=t)};
$('go').onclick=async()=>{$('go').disabled=true;$('out').innerHTML='';
 const body={heuristic:$('h').value,limit:+$('lim').value,patterns:+$('pat').value};if(upText){body.name=upName;body.text=upText}else body.circuit=$('bm').value;
 const r=await fetch('/api/run',{method:'POST',body:JSON.stringify(body)});if(!r.ok){$('msg').textContent=await r.text();$('go').disabled=false;return}poll()};
async function poll(){const s=await (await fetch('/api/status')).json();$('msg').textContent=s.msg+(s.total?` (${s.done}/${s.total} faults)`:'');
 $('fill').style.width=(s.total?100*s.done/s.total:0)+'%';if(s.state==='running')return setTimeout(poll,700);$('go').disabled=false;if(s.state==='done')show()}
async function show(){const R=await (await fetch('/api/result')).json();const st=Object.entries(R.status).map(([k,v])=>`${k}: ${v}`).join(' | ');
 const cr=Object.entries(R.spearman_vs_backtracks).map(([k,v])=>`${k}: ${v===null?'n/a (no backtracks)':v}`).join(' &nbsp;|&nbsp; ');
 $('out').innerHTML=`<div class=card><b>${R.circuit}</b>: ${R.inputs} inputs, ${R.outputs} outputs, ${R.gates} gates, ${R.faults} collapsed faults<br>${st}<br>
 mean backtracks ${R.mean_backtracks}, max ${R.max_backtracks}, faults with zero backtracks ${(100*R.zero_backtrack_share).toFixed(0)}%<br>
 <b>Spearman rho vs backtracks (detected faults):</b> ${cr} &nbsp; (blend weight on SCOAP ${R.alpha})<br><a href=/faults.csv>download per-fault CSV</a></div>
 <div class=card><b>Heat-map</b> (red = harder; panels: SCOAP, COP, composite, actual backtracks, residual)<br><img src="/heatmap.png?t=${Date.now()}"></div>
 <div class=card><b>20 hardest faults</b><table><tr><th>fault<th>status<th>backtracks<th>SCOAP<th>COP</tr>${R.top.map(t=>`<tr><td>${t.fault}<td>${t.status}<td>${t.backtracks}<td>${t.scoap??'inf'}<td>${t.cop??'inf'}</tr>`).join('')}</table></div>`}
</script>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode(); self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/": self.send(200, PAGE, "text/html; charset=utf-8")
        elif p == "/api/circuits": self.send(200, json.dumps(sorted(os.path.basename(f)[:-6] for f in glob.glob(os.path.join(HERE, "benchmarks", "*.bench")))))
        elif p == "/api/status": self.send(200, json.dumps({k: JOB[k] for k in ("state", "done", "total", "msg")}))
        elif p == "/api/result": self.send(200, json.dumps(JOB["result"] or {}))
        elif p == "/heatmap.png" and JOB["png"]: self.send(200, open(JOB["png"], "rb").read(), "image/png")
        elif p == "/faults.csv" and JOB["csv"]: self.send(200, open(JOB["csv"], "rb").read(), "text/csv")
        else: self.send(404, "not found", "text/plain")
    def do_POST(self):
        if self.path != "/api/run": return self.send(404, "not found", "text/plain")
        if JOB["state"] == "running": return self.send(409, "a run is already in progress", "text/plain")
        q = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if q.get("text"):
                name = os.path.basename(q.get("name") or "upload"); path = os.path.join(WORK, name + ".bench"); open(path, "w").write(q["text"].replace("\r\n", "\n"))
            else:
                name = os.path.basename(q["circuit"]); path = os.path.join(HERE, "benchmarks", name + ".bench")
            parse_bench(path, name)                                   # fail fast on a bad file
            threading.Thread(target=run_job, args=(path, name, q.get("heuristic", "first"), int(q.get("limit", 1000)), int(q.get("patterns", 5000))), daemon=True).start()
            JOB.update(state="running", done=0, total=0, msg="starting"); self.send(200, "{}")
        except Exception as e: self.send(400, f"could not read netlist: {e}", "text/plain")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8765); ap.add_argument("--no-browser", action="store_true"); a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H); url = f"http://127.0.0.1:{a.port}"; print(f"TestScope GUI running at {url}  (Ctrl+C to stop)")
    if not a.no_browser: threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
