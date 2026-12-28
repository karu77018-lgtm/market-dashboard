"""TradingView links that open the app on iPhone / iPad.

TradingView's universal-link file (https://www.tradingview.com/apple-app-site-association, read 2026-12-28) leaves
/chart/?symbol=... to the browser on purpose and hands /symbols/<EXCHANGE-TICKER>/ to the app.  So on iOS the links go to the
symbol page; everywhere else they keep opening the web chart.  The exchange of each ticker comes from one TradingView scan and
is stored in chart-data/tv-exchange.json; a name that is missing falls back to /symbols/<TICKER>/.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

FILE = "chart-data/tv-exchange.json"
URL = "https://scanner.tradingview.com/america/scan"
EXCHANGES = ("NASDAQ", "NYSE", "AMEX", "CBOE")
FUND_VOLUME = 200_000


def fetch(timeout: float = 40.0) -> list[tuple[str, str, str, float]]:
    body = json.dumps({"columns": ["name", "exchange", "type", "average_volume_30d_calc"], "range": [0, 20000],
                       "filter": [{"left": "exchange", "operation": "in_range", "right": list(EXCHANGES)}]}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (v38-market-dashboard)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        rows = json.loads(r.read().decode("utf-8")).get("data") or []
    return [(str(x["d"][0]).upper(), x["d"][1], str(x["d"][2]), float(x["d"][3] or 0)) for x in rows if x.get("d")]


def group(rows: list[tuple[str, str, str, float]], tickers: set[str]) -> dict[str, list[str]]:
    out: dict[str, set[str]] = {e: set() for e in EXCHANGES}
    for t, e, kind, vol in rows:
        if e in out and (t in tickers or (kind == "fund" and vol >= FUND_VOLUME)):
            out[e].add(t)
    return {e: sorted(v) for e, v in out.items() if v}


def write(root: Path) -> None:
    """Daily refresh; a short or failed scan keeps the stored file."""
    path = root / FILE
    try:
        tickers = set(json.loads((root / "chart-data" / "index.json").read_text(encoding="utf-8"))["ticker_to_shard"])
        got = group(fetch(), tickers)
        hit = len(tickers & {t for v in got.values() for t in v})
        if hit < .8 * len(tickers):
            raise ValueError(f"only {hit} of {len(tickers)} names")
        path.write_text(json.dumps(got, separators=(",", ":")), encoding="utf-8")
        print(f"TradingView links: exchange known for {hit}/{len(tickers)} names", flush=True)
    except Exception as exc:  # links only
        print(f"TradingView links: stored exchanges kept: {exc!r}", flush=True)


if __name__ == "__main__":
    write(Path("."))
