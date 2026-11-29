"""Supply/demand x company news, 2016-2026 (local research).

Event (fixed before looking at outcomes): an overnight gap of at least 3% (up or down) on volume of at least
2x the 50-day average, with close >= $10 and 50-day average dollar volume >= $20M on the day (point in time).
News flag: an SEC 8-K/6-K accepted between the previous session's 16:00 ET and the event day's 09:30 ET
(the window that made the gap). 9.01-only filings (exhibits) do not count. Earnings = item 2.02.
Reaction: down gap bought = close above the open; up gap sold = close below the open.
Outcome: buy at the next session's open, relative to SPY over 21 / 63 sessions (close).
Checks: two halves (2016-2020 / 2021-2026), liquidity halves, earnings vs other news; then a market-level
daily gauge (share of news-backed down gaps bought minus news-backed up gaps sold, 10-day mean) vs QQQ.
Bias: today's liquid list only (survivors).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK = Path("/home/claude/narr-work")
px = pd.read_parquet(WORK / "px10y.parquet")
O, C, V = px["Open"], px["Close"], px["Volume"]
spy_o, spy_c, qqq = O["SPY"], C["SPY"], C["QQQ"]
dates = C.index
filings = json.loads((WORK / "eightk.json").read_text())

# news windows -> set of (ticker, event session) with flags
sess = pd.DatetimeIndex(dates)
news = {}
for t, recs in filings.items():
    for acc, items, form in recs:
        it = set(x.strip() for x in (items or "").split(",") if x.strip())
        if form == "8-K" and (not it or it <= {"9.01"}):
            continue
        ts = pd.Timestamp(acc, tz="UTC").tz_convert("America/New_York")
        d = ts.tz_localize(None).normalize()
        minutes = ts.hour * 60 + ts.minute
        # filed before 09:30 -> that day's open; after 16:00 -> next session's open; in session -> not a gap window
        if minutes < 9 * 60 + 30:
            target = d
        elif minutes >= 16 * 60:
            target = d + pd.Timedelta(days=1)
        else:
            continue
        i = sess.searchsorted(target)
        if i >= len(sess):
            continue
        key = (t, sess[i])
        f = news.setdefault(key, {"earn": False, "other": False})
        if "2.02" in it:
            f["earn"] = True
        else:
            f["other"] = True
print("news windows", len(news))

prev = C.shift(1)
gap = O / prev - 1
vol50 = V.rolling(50, min_periods=40).mean().shift(1)
adv50 = (C * V).rolling(50, min_periods=40).mean().shift(1)
vr = V / vol50
rows = []
tick = [t for t in C.columns if t not in ("SPY", "QQQ")]
for t in tick:
    g, v, a, c, o = gap[t].values, vr[t].values, adv50[t].values, C[t].values, O[t].values
    ok = (np.abs(g) >= 0.03) & (v >= 2) & (c >= 10) & (a >= 2e7) & (dates >= "2016-01-01")
    for i in np.where(ok)[0]:
        if i + 1 >= len(dates):
            continue
        d = dates[i]
        f = news.get((t, d))
        rec = {"t": t, "date": d, "dir": "up" if g[i] > 0 else "down", "gap": g[i], "intra": c[i] / o[i] - 1,
               "news": "材料あり" if f else "材料なし", "earn": bool(f and f["earn"]), "adv": a[i]}
        e, es = o[i + 1] if i + 1 < len(o) else np.nan, spy_o.iloc[i + 1]
        for h in (21, 63):
            j = i + h
            rec[f"f{h}"] = (c[j] / e) / (spy_c.iloc[j] / es) - 1 if j < len(dates) and e > 0 and np.isfinite(c[j]) else np.nan
        rows.append(rec)
ev = pd.DataFrame(rows)
ev["react"] = np.where(ev["dir"] == "down", np.where(ev["intra"] > 0, "日中に買われた", "日中も売られた"),
                       np.where(ev["intra"] < 0, "日中に売られた", "日中も買われた"))
ev["half"] = np.where(ev["date"] < "2021-01-01", "2016-20", "2021-26")
ev["liq"] = np.where(ev["adv"] >= ev.groupby(ev["date"].dt.year)["adv"].transform("median"), "大", "小")
print("events", len(ev), ev.groupby(["dir", "news"]).size().to_dict())


def tab(x, by):
    return x.groupby(by).agg(n=("f63", "size"), med21=("f21", "median"), hit21=("f21", lambda s: (s.dropna() > 0).mean()),
                             med63=("f63", "median"), hit63=("f63", lambda s: (s.dropna() > 0).mean()),
                             p10_63=("f63", lambda s: s.dropna().quantile(.1)))


out = {}
pd.set_option("display.width", 200)
for d_ in ("down", "up"):
    x = ev[ev.dir == d_]
    t = tab(x, ["news", "react"])
    print(f"\n== {d_} gaps, all years\n", t.round(3))
    out[f"{d_}_all"] = json.loads(t.round(4).reset_index().to_json(orient="records", force_ascii=False))
    t = tab(x, ["half", "news", "react"])
    print(f"\n== {d_} gaps by half\n", t[["n", "med63", "hit63"]].round(3))
    out[f"{d_}_half"] = json.loads(t.round(4).reset_index().to_json(orient="records", force_ascii=False))
    t = tab(x[x.news == "材料あり"], ["earn", "react"])
    print(f"\n== {d_} gaps with news: earnings vs other\n", t[["n", "med63", "hit63"]].round(3))
    out[f"{d_}_earn"] = json.loads(t.round(4).reset_index().to_json(orient="records", force_ascii=False))
    t = tab(x, ["liq", "news", "react"])
    print(f"\n== {d_} gaps by liquidity\n", t[["n", "med63", "hit63"]].round(3))
    out[f"{d_}_liq"] = json.loads(t.round(4).reset_index().to_json(orient="records", force_ascii=False))
    # per year: is the key cell above the others?
    key = ("材料あり", "日中に買われた") if d_ == "down" else ("材料あり", "日中に売られた")
    yr = []
    for y, g in x.groupby(x.date.dt.year):
        k = g[(g.news == key[0]) & (g.react == key[1])]["f63"].dropna()
        rest = g[~((g.news == key[0]) & (g.react == key[1]))]["f63"].dropna()
        if len(k) >= 15:
            yr.append({"year": int(y), "n": int(len(k)), "key_med63": round(k.median(), 4), "rest_med63": round(rest.median(), 4)})
    yr = pd.DataFrame(yr)
    better = (yr.key_med63 > yr.rest_med63).sum() if d_ == "down" else (yr.key_med63 < yr.rest_med63).sum()
    print(f"\n{d_}: key cell {key} {'beats' if d_ == 'down' else 'lags'} the rest in {better} of {len(yr)} years")
    out[f"{d_}_years"] = {"in_expected_direction": int(better), "years": int(len(yr)), "rows": yr.to_dict(orient="records")}

# market-level gauge: daily (bought share of news-backed down gaps) - (sold share of news-backed up gaps)
nb = ev[ev.news == "材料あり"]
day = nb.groupby(["date", "dir"]).apply(lambda g: (g["react"].isin(["日中に買われた", "日中に売られた"])).mean()).unstack()
cnt = nb.groupby(["date", "dir"]).size().unstack().fillna(0)
gauge = (day["down"].fillna(np.nan) - day["up"]).reindex(dates)
w_ok = (cnt.reindex(dates).fillna(0).sum(axis=1).rolling(10).sum() >= 15)
g10 = (gauge.rolling(10, min_periods=5).mean() * 100).where(w_ok)
mk = pd.DataFrame({"g": g10})
for h in (20, 60):
    mk[f"q{h}"] = qqq.shift(-h) / qqq - 1
mk = mk.dropna()
res = {}
for half, g in [("all", mk), ("2016-20", mk[mk.index < "2021-01-01"]), ("2021-26", mk[mk.index >= "2021-01-01"])]:
    lo, hi = g[g.g <= g.g.quantile(.2)], g[g.g >= g.g.quantile(.8)]
    res[half] = {"days": int(len(g)), "corr20": round(g.g.corr(g.q20, method="spearman"), 3),
                 "corr60": round(g.g.corr(g.q60, method="spearman"), 3),
                 "low20_mean": round(lo.q20.mean(), 4), "high20_mean": round(hi.q20.mean(), 4)}
print("\n== market gauge (news-backed: down bought share - up sold share, 10d mean) vs QQQ", json.dumps(res, ensure_ascii=False))
out["market_gauge"] = res
out["events"] = int(len(ev))
out["news_share"] = round(float((ev.news == "材料あり").mean()), 3)
(HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
ev.to_parquet(WORK / "supply_events.parquet")
