"""Big single-day moves 2024-11 .. 2026-10 for the Jev news / no-news check (local research).

Universe: today's liquid list (close >= $10, 50-day average dollar volume >= $20M in chart-data),
so delisted names are missing (bias noted in the README). Daily bars from Yahoo, 2024-08 on.
Event (rule fixed before looking at outcomes):
  up   : close-to-close return >= +7% and volume >= 2.5x the 50-day average volume
  down : close-to-close return <= -7% and volume >= 2.5x the 50-day average volume
  and, on the event day, close >= $10 and 50-day average dollar volume >= $20M.
  gap flag: open >= previous close +5% (the theme-slot style gap).
One event per ticker per 10 sessions (the first). Inputs only go to events.json (ticker, date,
direction, size, gap, liquidity, company name for masking); outcomes stay local in outcomes.csv:
next-open entry, relative to SPY over 21 / 63 sessions.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
WORK = Path("/home/claude/narr-work")

idx = json.loads((ROOT / "chart-data/index.json").read_text())
rows = {}
for shard in sorted((ROOT / "chart-data").glob("shard-*.json")):
    rows.update(json.loads(shard.read_text()))
uni = []
for t, bars in rows.items():
    if len(bars) < 60 or not t.replace("-", "").isalpha():
        continue
    last = bars[-50:]
    adv = np.mean([b[4] * b[5] for b in last])
    if bars[-1][4] >= 10 and adv >= 2e7:
        uni.append(t)
uni = sorted(set(uni))
print("universe", len(uni))

cache = WORK / "events_ohlcv.parquet"
if cache.exists():
    px = pd.read_parquet(cache)
else:
    frames = []
    for i in range(0, len(uni) + 1, 200):
        chunk = uni[i:i + 200] + (["SPY"] if i == 0 else [])
        d = yf.download(chunk, start="2024-08-01", end="2026-11-28", progress=False, auto_adjust=True,
                        threads=True, group_by="column")
        frames.append(d)
        print("downloaded", i + len(chunk), flush=True)
    px = pd.concat(frames, axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    px.to_parquet(cache)
O, C, V = px["Open"], px["Close"], px["Volume"]
spy_o, spy_c = O["SPY"], C["SPY"]
ret = C.pct_change(fill_method=None)
gap = O / C.shift(1) - 1
vol50 = V.rolling(50, min_periods=40).mean().shift(1)
adv50 = (C * V).rolling(50, min_periods=40).mean().shift(1)
vr = V / vol50
names = {r["ticker"].upper(): r["title"] for r in json.loads((WORK / "sec_tickers.json").read_text()).values()}

ev, outc = [], []
dates = C.index
start, end = pd.Timestamp("2024-11-01"), pd.Timestamp("2026-10-31")
for t in uni:
    if t not in C.columns or t == "SPY":
        continue
    r, g, v, a, c = ret[t], gap[t], vr[t], adv50[t], C[t]
    up = (r >= 0.07) & (v >= 2.5)
    dn = (r <= -0.07) & (v >= 2.5)
    ok = (c >= 10) & (a >= 2e7) & (dates >= start) & (dates <= end)
    hits = np.where((up | dn) & ok)[0]
    last = -99
    for i in hits:
        if i - last < 10:
            continue
        last = i
        d = dates[i]
        rec = {"id": f"{t}-{d:%Y%m%d}", "ticker": t, "date": d.strftime("%Y-%m-%d"),
               "direction": "up" if r.iloc[i] > 0 else "down", "move": round(float(r.iloc[i]), 4),
               "gap": round(float(g.iloc[i]), 4) if np.isfinite(g.iloc[i]) else None,
               "volume_ratio": round(float(v.iloc[i]), 2), "adv50_musd": round(float(a.iloc[i]) / 1e6, 1),
               "name": names.get(t)}
        ev.append(rec)
        o = {"id": rec["id"]}
        if i + 1 < len(dates):
            e_px, e_spy = O[t].iloc[i + 1], spy_o.iloc[i + 1]
            for h in (21, 63):
                j = i + h
                if j < len(dates) and np.isfinite(C[t].iloc[j]) and np.isfinite(e_px) and e_px > 0:
                    o[f"f{h}"] = (C[t].iloc[j] / e_px) / (spy_c.iloc[j] / e_spy) - 1
        outc.append(o)
print("events", len(ev), pd.Series([e["direction"] for e in ev]).value_counts().to_dict())
(OUT / "events.json").write_text(json.dumps({"schema": "jev-move-events.v1", "rule": __doc__.strip(), "events": ev},
                                            ensure_ascii=False, indent=0))
pd.DataFrame(outc).to_csv(WORK / "event_outcomes.csv", index=False)
