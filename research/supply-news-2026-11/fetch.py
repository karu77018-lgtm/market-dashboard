"""Fetch daily bars (Yahoo, 2015-06 on) and SEC 8-K filings (EDGAR submissions) for today's liquid list. Local only.
Survivors only (today's list): noted as a bias. Writes to /home/claude/narr-work (not committed)."""
import json, sys, time
from pathlib import Path
import numpy as np, pandas as pd, requests, yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
WORK = Path("/home/claude/narr-work")
UA = {"User-Agent": "hika-dashboard research admin@example.com"}
rows = {}
for shard in sorted((ROOT / "chart-data").glob("shard-*.json")):
    rows.update(json.loads(shard.read_text()))
uni = sorted({t for t, b in rows.items() if len(b) >= 60 and t.replace("-", "").isalpha()
              and b[-1][4] >= 10 and np.mean([x[4] * x[5] for x in b[-50:]]) >= 2e7})
print("universe", len(uni))
px_path = WORK / "px10y.parquet"
if not px_path.exists():
    frames = []
    for i in range(0, len(uni), 150):
        chunk = uni[i:i + 150] + (["SPY", "QQQ"] if i == 0 else [])
        d = yf.download(chunk, start="2015-06-01", end="2026-11-28", progress=False, auto_adjust=True, threads=True)
        frames.append(d[["Open", "Close", "Volume"]])
        print("px", i + len(chunk), flush=True)
    px = pd.concat(frames, axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    px.to_parquet(px_path)
sec = {r["ticker"].upper().replace(".", "-"): r["cik_str"] for r in json.loads((WORK / "sec_tickers.json").read_text()).values()}
out_path = WORK / "eightk.json"
have = json.loads(out_path.read_text()) if out_path.exists() else {}
s = requests.Session(); s.headers.update(UA)

def get(url):
    for k in range(4):
        r = s.get(url, timeout=30)
        if r.status_code == 200:
            return r.json()
        time.sleep(1 + k * 2)
    return None

n = 0
for t in uni:
    if t in have or t not in sec:
        continue
    cik = f"{int(sec[t]):010d}"
    d = get(f"https://data.sec.gov/submissions/CIK{cik}.json"); time.sleep(0.15)
    if not d:
        continue
    blocks = [d["filings"]["recent"]]
    for f in d["filings"].get("files", []):
        if f.get("filingTo", "9999") >= "2015-06-01":
            x = get(f"https://data.sec.gov/submissions/{f['name']}"); time.sleep(0.15)
            if x:
                blocks.append(x)
    recs = []
    for b in blocks:
        for form, acc, items in zip(b["form"], b["acceptanceDateTime"], b["items"]):
            if form in ("8-K", "6-K") and acc >= "2015-06-01":
                recs.append([acc[:19], items, form])
    have[t] = recs
    n += 1
    if n % 200 == 0:
        out_path.write_text(json.dumps(have)); print("8-K", n, flush=True)
out_path.write_text(json.dumps(have))
print("done: tickers with filings", sum(1 for v in have.values() if v), "of", len(uni), "no CIK", sum(1 for t in uni if t not in sec))
