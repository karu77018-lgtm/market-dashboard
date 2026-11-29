"""Download adjusted daily closes for every ledger member, benchmark, sector and index (local only)."""
import json
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/home/claude/narr-work/closes.parquet")
led = json.loads((ROOT / "seed/narratives.json").read_text())
tickers = set(led["benchmarks"].values())
for n in led["narratives"]:
    tickers |= set(n["members"])
for m in ("US", "JP"):
    tickers |= set(led["sectors"][m]) | set(led["indices"][m])
tickers = sorted(tickers)
print(len(tickers), "tickers")
frames = []
for i in range(0, len(tickers), 25):
    chunk = tickers[i:i + 25]
    d = yf.download(chunk, start="2014-01-01", progress=False, auto_adjust=True, threads=True)["Close"]
    if isinstance(d, pd.Series):
        d = d.to_frame(chunk[0])
    frames.append(d)
close = pd.concat(frames, axis=1).sort_index()
missing = [t for t in tickers if t not in close.columns or close[t].dropna().empty]
print("missing:", missing)
OUT.parent.mkdir(parents=True, exist_ok=True)
close.to_parquet(OUT)
print(close.shape, close.index.min(), close.index.max())
