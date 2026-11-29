"""Weinstein stages on each story basket, alone and crossed with the narrative stage (local research).

Weinstein stage from weekly closes of the basket index (absolute price, fixed before the test):
  MA30 = 30-week average; slope = MA30 vs 4 weeks earlier; flat when |slope| <= 0.5%.
  Stage 2: close above MA30 and MA30 rising.   Stage 4: close below MA30 and MA30 falling.
  Otherwise (flat MA30, or price and slope disagree): Stage 3 if the last trending stage was 2,
  Stage 1 if it was 4.
The weekly stage is known at the week's last close and applied to the next week's sessions
(no look-ahead). Mansfield RS (relative line vs its 52-week average) is reported alongside.
Outcome: relative return vs the benchmark over the next 21 / 63 sessions (as in study.py).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from narrative_stage import align, basket_index, confirmed_stage, features, raw_stage  # noqa: E402

FLAT = 0.005


def weinstein_weekly(p: pd.Series) -> pd.Series:
    w = p.resample("W-FRI").last().dropna()
    ma = w.rolling(30, min_periods=30).mean()
    slope = ma / ma.shift(4) - 1
    out, last_trend = [], None
    for c, m, s in zip(w, ma, slope):
        if not np.isfinite(m) or not np.isfinite(s):
            out.append(None)
            continue
        if c > m and s > FLAT:
            st = 2
        elif c < m and s < -FLAT:
            st = 4
        else:
            st = 3 if last_trend == 2 else (1 if last_trend == 4 else None)
        if st in (2, 4):
            last_trend = st
        out.append(st)
    return pd.Series(out, index=w.index, dtype=object)


close = pd.read_parquet(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/narr-work/closes.parquet")
led = json.loads((ROOT / "seed/narratives.json").read_text())
rows = []
for n in led["narratives"]:
    b = led["benchmarks"][n["market"]]
    c = align(close, b)
    idx = basket_index(c, n["members"])
    f = features(idx, c[b])
    nar = confirmed_stage(raw_stage(f))
    wk = weinstein_weekly(f["p"])
    # known at Friday close -> applies from the next session on
    ws = wk.reindex(f.index, method="ffill").shift(1)
    relw = f["rel"].resample("W-FRI").last()
    mrs = (relw / relw.rolling(52, min_periods=52).mean() - 1).reindex(f.index, method="ffill").shift(1)
    d = pd.DataFrame({"nar": nar, "ws": ws, "mrs": mrs}, index=f.index)
    for h in (21, 63):
        d[f"f{h}"] = f["rel"].shift(-h) / f["rel"] - 1
    d = d[d.index >= "2016-01-04"].dropna(subset=["nar", "ws"])
    d["id"], d["market"] = n["id"], n["market"]
    rows.append(d)
a = pd.concat(rows)
a["half"] = np.where(a.index < "2021-01-01", "2016-20", "2021-26")
a["ws"] = a["ws"].astype(int)


def summ(g):
    x63, x21 = g["f63"].dropna(), g["f21"].dropna()
    return pd.Series({"share": len(g), "med21": x21.median(), "hit21": (x21 > 0).mean(),
                      "med63": x63.median(), "hit63": (x63 > 0).mean(), "p10_63": x63.quantile(0.1)})


out = {}
print("== Weinstein stage alone (all, then halves)")
for name, g in [("ALL", a)] + [(h, a[a.half == h]) for h in ("2016-20", "2021-26")] + [(m, a[a.market == m]) for m in ("US", "JP")]:
    t = g.groupby("ws").apply(summ)
    t["share"] = t["share"] / len(g)
    base = summ(g)
    print(f"\n-- {name}  (all days: med63 {base['med63']:+.3f}, hit63 {base['hit63']:.3f})")
    print(t.round(3))
    out[f"ws_{name}"] = json.loads(t.round(4).to_json(orient="index"))

print("\n== narrative stage x Weinstein stage (ALL, med63 / hit63 / days)")
cross = a.groupby(["nar", "ws"]).apply(summ)
cross = cross[cross["share"] >= 400]
print(cross[["share", "med21", "hit21", "med63", "hit63", "p10_63"]].round(3))
out["cross"] = {f"{k[0]}|{k[1]}": v for k, v in json.loads(cross.round(4).to_json(orient="index")).items()} if False else \
    {f"{i[0]}|{i[1]}": {c: (None if pd.isna(cross.loc[i, c]) else round(float(cross.loc[i, c]), 4)) for c in cross.columns} for i in cross.index}

print("\n== key splits by half (med63 / hit63)")
checks = {"疑い & W2": (a.nar == "疑い") & (a.ws == 2), "疑い & W3/4": (a.nar == "疑い") & (a.ws.isin([3, 4])),
          "浸透 & W2": (a.nar == "浸透") & (a.ws == 2), "浸透 & W3": (a.nar == "浸透") & (a.ws == 3),
          "過熱 & W2": (a.nar == "過熱") & (a.ws == 2), "芽生え & W1": (a.nar == "芽生え") & (a.ws == 1),
          "芽生え & W2": (a.nar == "芽生え") & (a.ws == 2), "崩壊 & W4": (a.nar == "崩壊") & (a.ws == 4),
          "崩壊 & W1": (a.nar == "崩壊") & (a.ws == 1), "休眠 & W1": (a.nar == "休眠") & (a.ws == 1)}
half_tab = {}
for k, m in checks.items():
    r = {}
    for h in ("2016-20", "2021-26"):
        g = a[m & (a.half == h)]
        x = g["f63"].dropna()
        r[h] = (round(x.median(), 3), round((x > 0).mean(), 3), int(len(g)))
    g = a[m]
    r["stories"] = int(g["id"].nunique())
    half_tab[k] = r
    print(f"{k:12s}", r)
out["half_checks"] = half_tab
for h in ("2016-20", "2021-26"):
    x = a[a.half == h]["f63"].dropna()
    print("all days", h, round(x.median(), 3), round((x > 0).mean(), 3))

# agreement: how often the two systems say the same thing
agree = pd.crosstab(a["nar"].values, a["ws"].values, normalize="index").round(2)
print("\n== where each narrative stage sits in Weinstein terms (row shares)\n", agree)
out["agreement"] = json.loads(agree.to_json(orient="index"))

# does the 疑い split hold inside each story? (median f63, W2 minus W3/4)
inner = []
for sid, g in a[a.nar == "疑い"].groupby("id"):
    x2, x34 = g[g.ws == 2]["f63"].dropna(), g[g.ws.isin([3, 4])]["f63"].dropna()
    if len(x2) >= 40 and len(x34) >= 40:
        inner.append(x2.median() - x34.median())
inner = np.array(inner)
print(f"\n疑い: W2 better than W3/4 inside {int((inner > 0).sum())} of {len(inner)} stories")
out["doubt_inner"] = {"w2_better": int((inner > 0).sum()), "stories": int(len(inner))}
(ROOT / "research/narrative-2026-11/weinstein-results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
