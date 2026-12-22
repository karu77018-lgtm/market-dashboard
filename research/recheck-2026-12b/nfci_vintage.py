"""NFCI signs with the values as first known (ALFRED vintages, weekly from 2011-06) instead of today's revised series.

Local only.  LAB holds idx.pkl (Yahoo), fred/NFCI.csv (revised) and fred/vin/*.csv (vintages).
A vintage is used from its release date on; before 2011-06 no vintage exists, so those events cannot be checked.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

LAB = os.environ.get("LAB", "/home/claude/lab")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
idx = pd.read_pickle(f"{LAB}/idx.pkl")
rev = pd.read_csv(f"{LAB}/fred/NFCI.csv", index_col=0, parse_dates=True).iloc[:, 0].astype(float).dropna()
V = pd.concat([pd.read_csv(f, index_col=0, parse_dates=True) for f in sorted(glob.glob(f"{LAB}/fred/vin/*.csv"))], axis=1, sort=True)
V.columns = pd.to_datetime([c.split("_")[-1] for c in V.columns])
V = V.loc[:, ~V.columns.duplicated()].sort_index(axis=1).apply(pd.to_numeric, errors="coerce")


def asof(s, d, lag=0):
    x = s[:d - pd.Timedelta(days=lag)]
    return float(x.iloc[-1]) if len(x) else np.nan


def known(d):
    c = V.columns[V.columns <= d]
    return V[c[-1]].dropna() if len(c) else None


# ------------------------------------------------ 局面チェック: rally starts of the Nasdaq-100
n = idx["Close"]["^NDX"].dropna().loc["1989-01-01":"2026-11-13"]
dd = n / n.rolling(252, min_periods=200).max() - 1
ma50, ret = n.rolling(50).mean(), n.pct_change()


def starts(rise, days, maxday):
    rows, indec = [], False
    for t in range(260, len(n)):
        c = n.iloc[t]
        if not indec:
            if dd.iloc[t] <= -0.10:
                indec, trough, ti, armed = True, c, t, True
            continue
        if dd.iloc[t] >= -0.02:
            indec = False
            continue
        if c < trough:
            trough, ti, armed = c, t, True
        elif armed and c >= trough * (1 + rise):
            armed, res = False, np.nan
            for j in range(t + 1, len(n)):
                if n.iloc[j] < trough:
                    res = 0.0
                    break
                if dd.iloc[j] >= -0.02:
                    res = 1.0
                    break
            s = int(c > ma50.iloc[t]) + int(t - ti > days) + int(ret.iloc[ti + 1:t + 1].max() * 100 < maxday)
            d = n.index[t]
            k = known(d)
            rows.append({"date": d, "ok": res, "score": s, "rev": asof(rev, d, 7) - asof(rev, d, 35),
                         "vin": np.nan if k is None else asof(k, d, 7) - asof(k, d, 35)})
    return pd.DataFrame(rows).dropna(subset=["ok"])


def f(z):
    return f"{int(z.ok.sum())}/{len(z)}" + (f"={z.ok.mean():.0%}" if len(z) else "")


for nm, a in (("+5%", (.05, 3, 3.7)), ("+10%", (.10, 10, 4.0))):
    R = starts(*a)
    print(f"== {nm}: decided {f(R)}")
    print("  all, revised:      ease", f(R[R.rev <= 0]), "| tight", f(R[R.rev > 0]))
    R["band"] = R.score.map({0: "0", 1: "1-2", 2: "1-2", 3: "3"})
    A, B = R[R.vin.isna()], R[R.vin.notna()]
    print("  before 2011-06, revised: ease", f(A[A.rev <= 0]), "| tight", f(A[A.rev > 0]))
    for c, w in (("rev", "revised "), ("vin", "as known")):
        print(f"  2011-06 on, {w}: ease", f(B[B[c] <= 0]), "| tight", f(B[B[c] > 0]), "| bands",
              {b: (f(g[g[c] <= 0]), f(g[g[c] > 0])) for b, g in B.groupby("band")})
    print("  sign differs:", int(((B.rev <= 0) != (B.vin <= 0)).sum()), "of", len(B))
    print(B.assign(rev=B.rev.round(3), vin=B.vin.round(3)).to_string(index=False))

# ------------------------------------------------ 先行アラート: NFCI up more than 0.05 in four weeks
q = idx["Adj Close"]["QQQ"].dropna()
gate = q > q.rolling(200).mean()
H = 40


def fires(cond, days):
    out, quiet = [], 20
    c = cond.reindex(days).fillna(False).astype(bool).to_numpy()
    for i, x in enumerate(c):
        if x and quiet >= 20:
            out.append(i)
        quiet = 0 if x else quiet + 1
    return out


days = q["2014-01-01":"2026-11-13"].index
g = gate.reindex(days)
turn = np.where((~g & (g.rolling(20).sum() == 20).shift(1, fill_value=False)).to_numpy())[0]
nxt = lambda i: next((p - i for p in turn if p > i), 999)  # noqa: E731
lp = pd.Series([asof(rev, d) - asof(rev, d, 28) for d in days], index=days)
rl = {}
for c in V.columns:          # the page's own rule: last value minus the one four rows earlier, on the values known that day
    s = V[c].dropna()
    if len(s) > 4:
        rl[c] = round(s.iloc[-1] - s.iloc[-5], 4)      # early vintages carry two decimals
rl = pd.Series(rl).sort_index()
vin = rl.reindex(rl.index.union(days)).ffill().reindex(days)
w = rev - rev.shift(4)
lagged = pd.Series([asof(w, d, 5) for d in days], index=days)   # revised values, but only from the release day on
print("== lead alert (NFCI +0.05 in 4 weeks), gate-off turns", len(turn), "vintages", V.shape[1])
for nm, s in (("revised, no release lag (as in lead.py)", lp), ("revised, release lag", lagged), ("as known that day", vin)):
    o = []
    for lo, hi in (("2014", "2019"), ("2020", "2026")):
        half = lambda i: lo <= str(days[i].year) <= hi  # noqa: E731
        fi = [i for i in fires(s > 0.05, days) if half(i) and g.iloc[i]]
        base = np.mean([nxt(i) <= H for i in range(len(days) - H) if half(i) and g.iloc[i]])
        hit = sum(nxt(i) <= H for i in fi)
        tp = [p for p in turn if half(p)]
        rec = sum(any(0 < p - i <= H for i in fi) for p in tp)
        o.append(f"{lo}-{hi}: hit {hit}/{len(fi)}={hit / max(len(fi), 1):.0%} (any day {base:.0%}), caught {rec}/{len(tp)}")
    print(f"  {nm:40s}", " | ".join(o))
pd.DataFrame({"vin": vin, "rev": lp}).to_pickle(f"{LAB}/nfci_alert.pkl")

# the overlap mark (two or more alerts within 10 sessions) on the page's own code and stored histories (2016-)
sys.path.insert(0, f"{ROOT}/scripts")
import lead_alerts as la  # noqa: E402

seed = json.load(open(f"{ROOT}/{la.SEED}"))
mc = json.load(open(f"{ROOT}/market-history/mc57-10y.json"))
pulse = pd.Series(mc["series"]["MC57"], index=pd.to_datetime(mc["dates"]), dtype=float).reindex(days)
ds = [str(d.date()) for d in days]
S0 = la.states({k: v for k, v in seed.items() if k not in ("nfci", "nfci4")}, ds, [None if v != v else v for v in pulse])
print("== overlap mark, 2016-")
for nm, extra in (("NFCI revised", lp > 0.05), ("NFCI as known", vin > 0.05), ("without NFCI", vin > 9)):
    lit = pd.DataFrame({k: S0[k] for k in ("risk", "f3", "score")}, index=days).assign(nfci=extra.reindex(days).fillna(False))
    both = lit.astype(int).rolling(10, min_periods=1).max().sum(axis=1) >= 2
    o = []
    for lo, hi in (("2016", "2019"), ("2020", "2026")):
        half = lambda i: lo <= str(days[i].year) <= hi  # noqa: E731
        fi = [i for i in fires(both, days) if half(i) and g.iloc[i]]
        tp = [p for p in turn if half(p)]
        hit = sum(nxt(i) <= H for i in fi)
        o.append(f"{lo}-{hi}: hit {hit}/{len(fi)}={hit / max(len(fi), 1):.0%}, caught {sum(any(0 < p - i <= H for i in fi) for p in tp)}/{len(tp)}")
    print(f"  {nm:15s}", " | ".join(o))
json.dump({str(d.date()): float(v) for d, v in rl.items() if str(d.date()) >= "2015-12-01"}, open(f"{LAB}/nfci4_known.json", "w"))
