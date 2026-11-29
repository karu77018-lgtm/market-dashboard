"""Short interest (FINRA consolidated, free API, 2020-01 on, twice a month) vs what comes next (local research).

Stocks: today's liquid list (1,716, survivors). The figure counts from settlement date + 11 calendar days
(FINRA publishes about 7 business days later). Measures: days to cover (short position / average daily volume)
and the change of the short position since the previous report. Outcome: next session's open after the known
date -> 21 / 63 sessions later, relative to SPY. Checked for all stocks and for trend-template stocks
(where a squeeze would help a breakout), by two halves (2020-22 / 2023-26).
"""
import io, json, time
from pathlib import Path
import numpy as np, pandas as pd, requests

HERE = Path(__file__).resolve().parent
WORK = Path("/home/claude/narr-work")
px = pd.read_parquet(WORK / "px10y.parquet")
O, C = px["Open"], px["Close"]
tick = [t for t in C.columns if t not in ("SPY", "QQQ")]
cache = WORK / "short_interest.parquet"
if not cache.exists():
    u = "https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest"
    frames = []
    for i in range(0, len(tick), 100):
        syms = [t.replace("-", ".") for t in tick[i:i + 100]]
        off = 0
        while True:
            body = {"limit": 5000, "offset": off,
                    "fields": ["symbolCode", "settlementDate", "currentShortPositionQuantity", "previousShortPositionQuantity",
                               "averageDailyVolumeQuantity", "daysToCoverQuantity"],
                    "domainFilters": [{"fieldName": "symbolCode", "values": syms}],
                    "compareFilters": [{"compareType": "GTE", "fieldName": "settlementDate", "fieldValue": "2020-01-01"}]}
            r = requests.post(u, json=body, headers={"Accept": "text/plain"}, timeout=90)
            df = pd.read_csv(io.StringIO(r.text))
            frames.append(df)
            off += 5000
            if len(df) < 5000:
                break
            time.sleep(0.5)
        print("SI", i + 100, flush=True)
    si = pd.concat(frames)
    si["symbolCode"] = si["symbolCode"].str.replace(".", "-", regex=False)
    si.to_parquet(cache)
si = pd.read_parquet(cache)
si["settlementDate"] = pd.to_datetime(si["settlementDate"])
si = si.drop_duplicates(["symbolCode", "settlementDate"])
si["dtc"] = si["daysToCoverQuantity"]
si["chg"] = si["currentShortPositionQuantity"] / si["previousShortPositionQuantity"].replace(0, np.nan) - 1
print("SI rows", len(si), si.settlementDate.nunique(), "dates")

ma50, ma150, ma200 = (C.rolling(n).mean() for n in (50, 150, 200))
hi252 = C.rolling(252, min_periods=200).max()
tt = (C > ma50) & (ma50 > ma150) & (ma150 > ma200) & (ma200 > ma200.shift(20)) & (C >= 0.75 * hi252)
dates = C.index
spy_o, spy_c = O["SPY"], C["SPY"]
rows = []
for sd, g in si.groupby("settlementDate"):
    known = sd + pd.Timedelta(days=11)
    i = dates.searchsorted(known)
    if i + 64 >= len(dates):
        continue
    for r in g.itertuples():
        t = r.symbolCode
        if t not in C.columns:
            continue
        e = O[t].iloc[i]
        if not np.isfinite(e) or e <= 0:
            continue
        rec = {"t": t, "date": dates[i], "dtc": r.dtc, "chg": r.chg, "tt": bool(tt[t].iloc[i - 1])}
        for h in (21, 63):
            cj = C[t].iloc[i + h - 1]
            rec[f"f{h}"] = (cj / e) / (spy_c.iloc[i + h - 1] / spy_o.iloc[i]) - 1 if np.isfinite(cj) else np.nan
        rows.append(rec)
d = pd.DataFrame(rows).dropna(subset=["dtc", "f21"])
d["half"] = np.where(d.date < "2023-01-01", "2020-22", "2023-26")
d["dtc_q"] = d.groupby("date")["dtc"].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False))
d["chg_q"] = d.groupby("date")["chg"].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) if s.notna().sum() >= 50 else np.nan)
print("obs", len(d))


def tab(x, by):
    return x.groupby(by).agg(n=("f21", "size"), med21=("f21", "median"), hit21=("f21", lambda s: (s > 0).mean()),
                             med63=("f63", "median"), hit63=("f63", lambda s: (s.dropna() > 0).mean())).round(4)


out = {}
pd.set_option("display.width", 200)
for name, x in (("all", d), ("trend_template", d[d.tt])):
    t1 = tab(x, ["half", "dtc_q"]); print(f"\n== {name}: days-to-cover fifth (0 low .. 4 high)\n", t1)
    t2 = tab(x, ["half", "chg_q"]); print(f"\n== {name}: short position change fifth (0 falling .. 4 rising)\n", t2)
    out[name] = {"dtc": json.loads(t1.reset_index().to_json(orient="records")), "chg": json.loads(t2.reset_index().to_json(orient="records"))}
ic = d.groupby("date").apply(lambda g: g["dtc"].corr(g["f63"], method="spearman"))
out["ic_dtc_f63_mean"] = round(float(ic.mean()), 4)
out["ic_dtc_f63_positive_share"] = round(float((ic > 0).mean()), 3)
print("\nper-date rank corr dtc~f63: mean", out["ic_dtc_f63_mean"], "positive share", out["ic_dtc_f63_positive_share"])
(HERE / "short-interest-results.json").write_text(json.dumps(out, indent=1, default=str))
