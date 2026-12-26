"""決算が近い銘柄は新規で買わない（2026-12-28の判定から）: next earnings dates for the Positions rows.

``days`` = trading sessions from the judged close to the session whose open first trades on the report (after the
close -> the next session, before the open -> that day), the count research/earnings-gate-2026-12 used.  1 = the next
open, the one a 本命 would be bought at, already trades on the report.

Sources (names of the shown rows only): the TradingView screener; a date it does not mark as confirmed (no
before-open / after-close flag) is checked against Yahoo for the rows that could be bought, and the EARLIER one is
used.  Nothing found = unknown: it is shown as such and does not block.  Never raises, never blocks publication.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from market_calendar import is_trading_day
from swing_allocation import ER_DAYS, ER_FROM

NY = ZoneInfo("America/New_York")
TV_URL = "https://scanner.tradingview.com/america/scan"
COLS = ["name", "earnings_release_next_date", "earnings_release_next_time", "earnings_release_date",
        "earnings_release_time"]
FAR = 80  # further than one quarter: a date in between is missing


def next_session(day: date) -> date:
    day += timedelta(days=1)
    while not is_trading_day(day):
        day += timedelta(days=1)
    return day


def reaction(day: date, after_close: bool) -> date:
    """First session that trades on a report of ``day``."""
    return day if is_trading_day(day) and not after_close else next_session(day)


def sessions_until(session: str, target: date) -> int | None:
    day, n = date.fromisoformat(session), 0
    if target <= day:
        return None
    while day < target and n <= FAR:
        day = next_session(day)
        n += 1
    return n if n <= FAR else None


def _scan(tickers: list[str], timeout: float = 25.0) -> dict[str, list]:
    body = {"columns": COLS, "range": [0, len(tickers) + 50], "options": {"lang": "en"},
            "filter": [{"left": "exchange", "operation": "in_range", "right": ["NYSE", "NASDAQ", "AMEX"]},
                       {"left": "name", "operation": "in_range", "right": tickers}]}
    req = urllib.request.Request(TV_URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json",
                                          "User-Agent": "Mozilla/5.0 (v38-market-dashboard)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        rows = json.loads(r.read().decode("utf-8")).get("data") or []
    return {str(x["d"][0]).upper(): x["d"] for x in rows if x.get("d")}


def from_tv(row: list, session: str) -> dict | None:
    """The first report that has not traded yet at ``session``'s close: the latest one (published that evening) or the next."""
    _, nxt, nflag, last, lflag = row
    out = []
    for ts, flag, sure in ((last, lflag, True), (nxt, nflag, nflag in (1, -1))):
        if not isinstance(ts, (int, float)) or ts <= 0:
            continue
        at = datetime.fromtimestamp(ts, timezone.utc).astimezone(NY)
        # an unconfirmed date carries no time of day: the company's last report tells which side it uses
        flag = flag if flag in (1, -1) else lflag if lflag in (1, -1) else (1 if at.hour >= 12 else -1)
        day = reaction(at.date(), flag == 1)
        if day.isoformat() > session:
            out.append({"r": day.isoformat(), "d": at.date().isoformat(), "sure": sure})
    return min(out, key=lambda x: x["r"]) if out else None


def from_yahoo(ticker: str, session: str) -> dict | None:
    import yfinance as yf
    frame = yf.Ticker(ticker).get_earnings_dates(limit=8)
    out = []
    for at in ([] if frame is None else frame.index):
        at = at.to_pydatetime().astimezone(NY)
        day = reaction(at.date(), at.hour >= 12)
        if day.isoformat() > session:
            out.append({"r": day.isoformat(), "d": at.date().isoformat(), "sure": False})
    return min(out, key=lambda x: x["r"]) if out else None


def fetch(tickers: list[str], session: str, buys: set[str] = frozenset(), scan=_scan, yahoo=from_yahoo) -> dict[str, dict]:
    """{ticker: {"r": reaction session, "d": report date, "sure": confirmed}} for the names that have one."""
    tickers = sorted({t.upper() for t in tickers})
    out: dict[str, dict] = {}
    if not tickers:
        return out
    try:
        rows = scan(tickers)
    except Exception as exc:
        print(f"earnings dates: TradingView lookup failed: {exc!r}", flush=True)
        rows = {}
    for t in tickers:
        try:
            got = from_tv(rows[t], session) if t in rows else None
        except Exception:
            got = None
        if t in buys and not (got and got["sure"]):
            try:
                other = yahoo(t, session)
            except Exception as exc:
                print(f"earnings dates: Yahoo lookup failed for {t}: {exc!r}", flush=True)
                other = None
            got = min((x for x in (got, other) if x), key=lambda x: x["r"], default=None)
        if got:
            out[t] = got
    print(f"earnings dates: {len(out)}/{len(tickers)}", flush=True)
    return out


def mark(rows: list[dict], found: dict[str, dict], session: str) -> None:
    """r["er"] = {"n": sessions, "d": report date, "sure"}; r["er_block"] = too close to buy (from ER_FROM on)."""
    for r in rows:
        x = found.get(r["ticker"])
        n = sessions_until(session, date.fromisoformat(x["r"])) if x else None
        r["er"] = {"n": n, "d": x["d"], "sure": bool(x.get("sure"))} if n else None
        r["er_block"] = bool(n and n <= ER_DAYS and session >= ER_FROM)


def near(r: dict) -> bool:
    return bool(r.get("er") and r["er"]["n"] <= ER_DAYS)


def chip(r: dict, always: bool = False) -> str:
    """決算まで○日: always on the rows to buy, elsewhere only when it is near."""
    if "er" not in r or not (always or near(r)):
        return ""
    x = r["er"]
    if not x:
        return '<span class="sw-c old">決算日が不明・買う前に確認</span>'
    d = date.fromisoformat(x["d"])
    tail = "" if x["sure"] else "ごろ・日付は未確定"
    cls = 'class="sw-c old" data-er="near"' if near(r) else 'class="sw-c"'
    return (f'<span {cls}>'
            f'決算まで{x["n"]}日（{d.month}/{d.day}{tail}）</span>')
