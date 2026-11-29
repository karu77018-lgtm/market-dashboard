"""Leveraged ETF end-of-day rebalancing: does it push the last half hour and fade the next morning? (local research)

Daily-reset funds must trade AUM x L x (L-1) x (day's return) near the close, in the direction of the move
(inverse funds too). Today's AUM (Yahoo totalAssets, 2026-11) is used for the size; history of AUM is not free,
so the size is a scale, not a daily estimate. Test with Yahoo hourly bars (2024-01 .. 2026-11):
  r_pre  = 15:30 price / previous close - 1;  r_last = close / 15:30 price - 1;  r_night = next open / close - 1.
If rebalancing matters, r_last follows r_pre and r_night partly reverses it, more so where the rebalance is large
relative to the market's trading (semis > Nasdaq-100 > S&P 500).
"""
import json
from pathlib import Path
import numpy as np, pandas as pd, yfinance as yf

HERE = Path(__file__).resolve().parent
FUNDS = {"QQQ": {"TQQQ": 3, "SQQQ": -3, "QLD": 2, "QID": -2}, "SOXX": {"SOXL": 3, "SOXS": -3, "USD": 2},
         "SPY": {"UPRO": 3, "SPXU": -3, "SSO": 2, "SDS": -2, "SPXL": 3, "SPXS": -3}}
aum = {}
for u, fs in FUNDS.items():
    tot = 0
    for f, lev in fs.items():
        a = yf.Ticker(f).info.get("totalAssets") or 0
        tot += a * lev * (lev - 1)
    aum[u] = tot
h = yf.download(list(FUNDS), period="730d", interval="1h", progress=False, auto_adjust=True)
d = yf.download(list(FUNDS), start="2023-12-01", progress=False, auto_adjust=True)
out = {"rebalance_per_1pct_move_usd_bn": {u: round(a * 0.01 / 1e9, 2) for u, a in aum.items()}}
res = {}
for u in FUNDS:
    hc, ho = h["Close"][u].dropna(), h["Open"][u].dropna()
    hc.index = hc.index.tz_convert("America/New_York"); ho.index = ho.index.tz_convert("America/New_York")
    day = hc.index.normalize().tz_localize(None)
    # all prices from the same hourly series (one adjustment basis)
    p1530 = hc[(hc.index.hour == 14) & (hc.index.minute == 30)]   # bar 14:30-15:30 -> price at 15:30
    p1530.index = p1530.index.normalize().tz_localize(None)
    close = hc.groupby(day).last()                                   # last bar (15:30-16:00) close
    oday = ho.index.normalize().tz_localize(None)
    opn = ho.groupby(oday).first()
    dv = (d["Close"][u] * d["Volume"][u]).rolling(20).mean()
    df = pd.DataFrame({"c": close, "o": opn, "p": p1530}).join(dv.rename("dv"), how="left").dropna(subset=["c", "o", "p"])
    df["prev"] = df.c.shift(1)
    df["r_pre"] = df.p / df.prev - 1
    df["r_last"] = df.c / df.p - 1
    df["r_night"] = df.o.shift(-1) / df.c - 1
    df["r_next"] = df.c.shift(-1) / df.c - 1
    df["dv"] = df["dv"].ffill()
    df = df.dropna()
    df["half"] = np.where(df.index < "2025-06-01", "2024-01..2025-05", "2025-06..2026-11")
    r = {"days": int(len(df)), "rebalance_share_of_dollar_volume_per_1pct": round(aum[u] * 0.01 / df.dv.median(), 3)}
    for k, g in [("all", df)] + list(df.groupby("half")):
        b = np.polyfit(g.r_pre, g.r_last, 1)[0]
        r[k] = {"corr_pre_last": round(g.r_pre.corr(g.r_last), 3), "beta_last_on_pre": round(b, 4),
                "corr_pre_night": round(g.r_pre.corr(g.r_night), 3), "corr_pre_nextday": round(g.r_pre.corr(g.r_next), 3)}
        big_up, big_dn = g[g.r_pre >= g.r_pre.quantile(.9)], g[g.r_pre <= g.r_pre.quantile(.1)]
        r[k].update({"bigup_last_mean_bp": round(big_up.r_last.mean() * 1e4, 1), "bigdn_last_mean_bp": round(big_dn.r_last.mean() * 1e4, 1),
                     "bigup_night_mean_bp": round(big_up.r_night.mean() * 1e4, 1), "bigdn_night_mean_bp": round(big_dn.r_night.mean() * 1e4, 1),
                     "all_last_mean_bp": round(g.r_last.mean() * 1e4, 1), "all_night_mean_bp": round(g.r_night.mean() * 1e4, 1)})
    res[u] = r
out["by_underlying"] = res
print(json.dumps(out, indent=1))
(HERE / "levetf-results.json").write_text(json.dumps(out, indent=1))
