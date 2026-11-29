"""S&P 500 additions around the effective date, and quarter-end rebalancing (local research).

A. Additions: Wikipedia list of current S&P 500 members with "Date added" (names added and later removed are
   missing; announcement dates are not in the table). Returns vs SPY: 5 sessions before the effective date to its close (run-up),
   next session's open to +20 / +60 sessions (after). 2016-2026. Removed names are not tested (many delisted).
B. Quarter-end: quarter-to-date SPY minus TLT return up to 6 sessions before the quarter end; then SPY's
   return over the last 5 sessions of the quarter and the first 5 of the next. Pension rebalancing would sell
   stocks into the quarter end after a strong stock quarter. 2004-2026.
"""
import io, json
from pathlib import Path
import numpy as np, pandas as pd, requests, yfinance as yf

HERE = Path(__file__).resolve().parent
html = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", headers={"User-Agent": "Mozilla/5.0"}, timeout=30).text
tabs = pd.read_html(io.StringIO(html))
ch = tabs[0]  # current constituents with "Date added" (the change log table is no longer on this page)
ch["date"] = pd.to_datetime(ch["Date added"], errors="coerce")
add = ch[(ch["date"] >= "2016-01-01") & (ch["date"] <= "2026-08-31")][["date", "Symbol"]].dropna()
add.columns = ["date", "t"]
add["t"] = add["t"].astype(str).str.replace(".", "-", regex=False).str.strip()
print("additions", len(add))
tick = sorted(set(add.t)) + ["SPY"]
px = yf.download(tick, start="2015-10-01", end="2026-11-28", progress=False, auto_adjust=True)
C, O = px["Close"], px["Open"]
rows = []
for r in add.itertuples():
    if r.t not in C.columns or C[r.t].dropna().empty:
        continue
    idx = C.index
    i = idx.searchsorted(r.date)
    if i >= len(idx) or i < 6:
        continue
    # effective date is usually a Monday open: the index funds buy at the prior Friday's close
    j = i - 1
    c = C[r.t]
    rel = lambda a, b, pa, pb: (pb / pa) / (C["SPY"].iloc[b] / C["SPY"].iloc[a]) - 1
    rec = {"t": r.t, "date": str(r.date.date())}
    if np.isfinite(c.iloc[j - 5]) and np.isfinite(c.iloc[j]):
        rec["pre5"] = rel(j - 5, j, c.iloc[j - 5], c.iloc[j])
    for h in (20, 60):
        k = j + 1 + h
        if k < len(idx) and np.isfinite(O[r.t].iloc[j + 1]) and np.isfinite(c.iloc[k]):
            rec[f"post{h}"] = (c.iloc[k] / O[r.t].iloc[j + 1]) / (C["SPY"].iloc[k] / O["SPY"].iloc[j + 1]) - 1
    rows.append(rec)
a = pd.DataFrame(rows)
a["half"] = np.where(a.date < "2021-01-01", "2016-20", "2021-26")
A = {}
for k, g in [("all", a)] + list(a.groupby("half")):
    A[k] = {"n": int(len(g))}
    for c in ("pre5", "post20", "post60"):
        x = g[c].dropna()
        A[k][c] = {"median": round(x.median(), 4), "mean": round(x.mean(), 4), "above_spy": round((x > 0).mean(), 3)}
print("A", json.dumps(A, indent=1))

q = yf.download(["SPY", "TLT"], start="2003-12-01", end="2026-11-28", progress=False, auto_adjust=True)["Close"].dropna()
qe = q.groupby(q.index.to_period("Q")).apply(lambda g: g.index[-1])
B = []
for per, end in qe.items():
    i = q.index.get_loc(end)
    start = q.index.searchsorted(per.start_time) - 1
    if start < 0 or i + 5 >= len(q) or i - 6 <= start:
        continue
    s = q.iloc[i - 6] / q.iloc[start] - 1
    B.append({"q": str(per), "spread": s["SPY"] - s["TLT"], "last5": q["SPY"].iloc[i] / q["SPY"].iloc[i - 5] - 1,
              "first5": q["SPY"].iloc[i + 5] / q["SPY"].iloc[i] - 1})
b = pd.DataFrame(B)
lo, hi = b[b.spread <= b.spread.quantile(1 / 3)], b[b.spread >= b.spread.quantile(2 / 3)]
Bres = {"quarters": int(len(b)), "corr_spread_last5": round(b.spread.corr(b.last5, method="spearman"), 3),
        "corr_spread_first5": round(b.spread.corr(b.first5, method="spearman"), 3),
        "stocks_strong_last5_mean": round(hi.last5.mean(), 4), "stocks_weak_last5_mean": round(lo.last5.mean(), 4),
        "stocks_strong_first5_mean": round(hi.first5.mean(), 4), "stocks_weak_first5_mean": round(lo.first5.mean(), 4)}
for k, g in (("2004-14", b[b.q < "2015"]), ("2015-26", b[b.q >= "2015"])):
    Bres[k] = {"n": int(len(g)), "corr_spread_last5": round(g.spread.corr(g.last5, method="spearman"), 3),
               "corr_spread_first5": round(g.spread.corr(g.first5, method="spearman"), 3)}
print("B", json.dumps(Bres, indent=1))
(HERE / "index-qe-results.json").write_text(json.dumps({"additions": A, "quarter_end": Bres}, indent=1))
