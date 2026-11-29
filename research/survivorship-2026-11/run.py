"""How much do missing delisted names flatter 本命? (one-off research run on GitHub Actions, owner-approved 2026-11-29)

Massive's grouped daily bars list every US stock that traded that day, delisted ones included.  ~2 years are on
the free plan, so 本命 can be rebuilt (same rule code as research/adds-2026-10/fullrule_signals.py, plus today's
UD < 1.4 and 2x-52-week-low conditions) for roughly the last year.  Each signal is marked "survivor" if the ticker
is still in chart-data today.  Only derived counts and returns are written (no vendor bars are stored).
"""
import json, math, os, sys, time
from datetime import date, timedelta
from pathlib import Path
import numpy as np, pandas as pd, requests
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from swing_screener import structure_pivot, MIN_PRICE, MIN_DV, DV_PCT, RS189_PCT, MAX_VC, MAX_VDRY, MAX_CHG, MAX_PREV_CHG
from breakout_health import _sar_up_at
key = os.environ["MASSIVE_API_KEY"]
s = requests.Session()
rows = []
d = date(2024, 11, 1)
while d <= date.today() - timedelta(days=1):
    if d.weekday() < 5:
        for k in range(5):
            r = s.get(f"https://api.massive.com/v2/aggs/grouped/locale/us/market/stocks/{d.isoformat()}",
                      params={"adjusted": "true", "apiKey": key}, timeout=60)
            if r.status_code == 200: break
            time.sleep(15)
        res = (r.json() or {}).get("results") or [] if r.status_code == 200 else []
        for x in res:
            t = x.get("T")
            if t and t.replace("-", "").replace(".", "").isalpha() and len(t) <= 5:
                rows.append((d.isoformat(), t, x.get("o"), x.get("h"), x.get("l"), x.get("c"), x.get("v")))
        time.sleep(12.5)
    d += timedelta(days=1)
df = pd.DataFrame(rows, columns=["date", "t", "o", "h", "l", "c", "v"])
df["date"] = pd.to_datetime(df["date"])
print("bars", len(df), "days", df.date.nunique(), "tickers", df.t.nunique(), flush=True)
P = {k: df.pivot_table(index="date", columns="t", values=k, aggfunc="last").sort_index() for k in ("o", "h", "l", "c", "v")}
O, H, L, C, V = P["o"], P["h"], P["l"], P["c"], P["v"]
ma50, ma150, ma200 = (C.rolling(n, min_periods=n).mean() for n in (50, 150, 200))
hi252 = H.rolling(252, min_periods=200).max()
dv50 = (C * V).rolling(50, min_periods=40).mean()
dr = H / L - 1
vc = dr.rolling(10).mean() / dr.rolling(50).mean()
vdry = V.rolling(5).mean() / V.rolling(50).mean()
chg = (C / C.shift(1) - 1).round(9)
liquid = (C >= MIN_PRICE) & (dv50 >= MIN_DV)
tt = (C > ma50) & (ma50 > ma150) & (ma150 > ma200) & (ma200 > ma200.shift(20)) & (C >= 0.75 * hi252)
dvp = dv50.where(liquid).rank(axis=1, pct=True) * 100
r189 = C / C.shift(189) - 1
rsp = r189.where(liquid).rank(axis=1, pct=True) * 100
timing = (vc <= MAX_VC) & (vdry <= MAX_VDRY) & (chg < MAX_CHG) & (chg.shift(1) <= MAX_PREV_CHG)
up = V.where(chg > 0).rolling(50, min_periods=15).mean(); dn = V.where(chg < 0).rolling(50, min_periods=15).mean()
ud = up / dn
low252 = L.rolling(252, min_periods=200).min()
sig = (liquid & tt & (dvp >= DV_PCT) & (rsp >= RS189_PCT) & timing)
sig = sig[sig.any(axis=1)]
idx = json.loads((ROOT / "chart-data/index.json").read_text())
alive = set(idx["ticker_to_shard"])
cache = {}; out = []
Hn, Ln, Cn = H.to_numpy(float), L.to_numpy(float), C.to_numpy(float)
pos_of = {dd: i for i, dd in enumerate(C.index)}
for dd, row in sig.iterrows():
    i = pos_of[dd]
    for t in row.index[row.to_numpy()]:
        j = C.columns.get_loc(t)
        try:
            if not _sar_up_at(cache, t, H, L, C, dd): continue
        except Exception:
            continue
        px = Cn[i, j]
        line, hl = structure_pivot(Hn[max(0, i - 259):i + 1, j], Ln[max(0, i - 259):i + 1, j])
        inside = not math.isnan(line) and px <= line
        if inside and line > hl and (px - hl) / (line - hl) < 0.5: continue
        cur = bool(ud.iat[i, j] < 1.4 and px >= 2 * low252.iat[i, j])
        rec = {"date": dd.strftime("%Y-%m-%d"), "survivor": t in alive, "current_rule": cur}
        for h in (20, 60):
            k = i + h
            if k < len(C.index):
                c2 = Cn[k, j]
                if not np.isfinite(c2):  # delisted inside the window: last available close
                    fin = np.where(np.isfinite(Cn[i:k + 1, j]))[0]
                    c2 = Cn[i + fin[-1], j]; rec[f"gone{h}"] = True
                rec[f"f{h}"] = round(float(c2 / px - 1), 5)
        out.append(rec)
res = pd.DataFrame(out)
summ = {"signals": int(len(res)), "first": res.date.min() if len(res) else None, "last": res.date.max() if len(res) else None}
for nm, g in (("all", res), ("current_rule", res[res.current_rule])):
    summ[nm] = {"n": int(len(g)), "non_survivors": int((~g.survivor).sum())}
    for surv in (True, False):
        x = g[g.survivor == surv]
        for h in (20, 60):
            v = x[f"f{h}"].dropna() if f"f{h}" in x else pd.Series(dtype=float)
            summ[nm][f"{'survivor' if surv else 'delisted_or_renamed'}_f{h}"] = {"n": int(len(v)), "mean": round(float(v.mean()), 4) if len(v) else None,
                                                                                  "median": round(float(v.median()), 4) if len(v) else None}
print(json.dumps(summ, indent=1))
(Path(__file__).resolve().parent / "results.json").write_text(json.dumps(summ, indent=1))
