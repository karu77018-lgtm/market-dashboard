"""Daily OHLCV with highs and lows (Yahoo, 2024-05 on) for today's liquid list. Local only."""
import json
from pathlib import Path
import numpy as np, pandas as pd, yfinance as yf
ROOT = Path(__file__).resolve().parents[2]
rows = {}
for s in sorted((ROOT / "chart-data").glob("shard-*.json")):
    rows.update(json.loads(s.read_text()))
uni = sorted({t for t, b in rows.items() if len(b) >= 60 and t.replace("-", "").isalpha()
              and b[-1][4] >= 10 and np.mean([x[4] * x[5] for x in b[-50:]]) >= 2e7})
frames = []
for i in range(0, len(uni), 150):
    chunk = uni[i:i + 150] + (["SPY", "QQQ"] if i == 0 else [])
    d = yf.download(chunk, start="2024-05-01", end="2026-11-28", progress=False, auto_adjust=True, threads=True)
    frames.append(d[["Open", "High", "Low", "Close", "Volume"]])
px = pd.concat(frames, axis=1); px = px.loc[:, ~px.columns.duplicated()]
px.to_parquet("/home/claude/narr-work/ohlc2y.parquet"); print(px.shape)
