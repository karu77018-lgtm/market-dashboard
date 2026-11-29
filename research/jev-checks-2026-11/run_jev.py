#!/usr/bin/env python3
"""Two Jev checks (one-off research run on GitHub Actions, approved by the owner 2026-11-29).

events : for every big move in events.json, the Massive news tagged with the ticker from the previous
         session's close to the event day's close (one market-wide pass per month, free-plan pacing).
         No article -> "no news" (Jev not asked). Otherwise Jev (3 runs, persist=false) is asked, with
         the ticker and company name masked, whether the articles explain the move and what kind of news it is.
doubt  : the 29 stories x 25 months of headlines (Google News), asked whether the worries are about the
         business (demand, orders, earnings, guidance) or only about price, valuation, positioning or the market.
Only ids, counts and probabilities are written; vendor text stays in memory. Outcomes are never sent.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from run_jev_live_shadow import MASSIVE_NEWS_URL, normalize_news, request_json  # noqa: E402
from jev_backfill import mask_text, name_variants  # noqa: E402
import jev_narrative as jn  # noqa: E402

EVENT_Q = {
    "EV01_explains": {"type": "boolean", "instructions": "The state describes one large single-day stock move (direction and size) and the news articles about this company published from the previous close to the close of that day. Does any article report company-specific news that plausibly explains a move of this size on this day?"},
    "EV02_fundamental": {"type": "boolean", "instructions": "Is the main news about the company's own business results or outlook, for example earnings, revenue, guidance, orders, contracts, product launches, or regulatory approvals?"},
    "EV03_other_corporate": {"type": "boolean", "instructions": "Is the main news a corporate or market event other than business results, for example an analyst rating change, index inclusion, share offering or financing, merger talks, lawsuit, or management change?"},
    "EV04_sympathy": {"type": "boolean", "instructions": "Do the articles suggest the move came mainly from a sector, peer, theme, commodity, or market-wide move rather than from this company's own news?"},
}
DOUBT_Q = {
    "DB01_business_damage": {"type": "boolean", "instructions": "The state names one market story and lists headlines about it. Do the headlines report damage to the story's business fundamentals, for example falling demand, order or price cuts, weaker earnings or guidance, lost customers, or new restrictions that reduce sales?"},
    "DB02_price_only": {"type": "boolean", "instructions": "Are the worries in these headlines mainly about valuation, positioning, profit-taking, interest rates, or the broad market, rather than about the companies' businesses?"},
    "DB03_price_reports": {"type": "boolean", "instructions": "Do most of these headlines simply report that the stocks rose or fell, without giving a business reason?"},
}


def jev(state, questions, url, secret, session):
    body = {"state": state, "questions": questions, "runs": 3, "persist": False, "responseMode": "json"}
    for attempt in range(4):
        try:
            r = session.post(url, headers={"Authorization": f"Bearer {secret}"}, json=body, timeout=120)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(2 ** attempt * 3, 30))
            continue
        if r.status_code != 200:
            return None
        agg = (r.json() or {}).get("aggregate") or {}
        return {q: (agg.get(q) or {}).get("probabilityMean") for q in questions}
    return None


def prev_weekday(d: date) -> date:
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def run_events(url, secret, key, workers, out_path):
    events = json.loads((HERE / "events.json").read_text())["events"]
    windows = {}
    for e in events:
        d = date.fromisoformat(e["date"])
        start = datetime.combine(prev_weekday(d), datetime.min.time(), timezone.utc) + timedelta(hours=20, minutes=30)
        end = datetime.combine(d, datetime.min.time(), timezone.utc) + timedelta(hours=21)
        windows[e["id"]] = (start, end)
    by_ticker = defaultdict(list)
    for e in events:
        by_ticker[e["ticker"]].append(e["id"])
    wanted = set(by_ticker)
    rows_for = defaultdict(list)          # ticker -> raw rows touching its event windows
    client = requests.Session()
    months = sorted({e["date"][:7] for e in events})
    pages_total = 0
    for m in months:
        y, mo = map(int, m.split("-"))
        m0 = datetime(y, mo, 1, tzinfo=timezone.utc) - timedelta(days=4)
        m1 = (datetime(y, mo, 28, tzinfo=timezone.utc) + timedelta(days=4)).replace(day=1)
        params = {"published_utc.gte": m0.strftime("%Y-%m-%dT%H:%M:%SZ"), "published_utc.lt": m1.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "sort": "published_utc", "order": "asc", "limit": 1000, "apiKey": key}
        next_url, pages = None, 0
        while True:
            payload = request_json(client, next_url or MASSIVE_NEWS_URL, params=({"apiKey": key} if next_url else params), timeout=60)
            pages += 1
            for row in payload.get("results") or []:
                for t in row.get("tickers") or []:
                    t = str(t).upper()
                    if t in wanted:
                        rows_for[t].append(row)
            next_url = payload.get("next_url")
            time.sleep(13)
            if not next_url or pages > 120:
                break
        pages_total += pages
        print(f"news {m}: {pages} pages", flush=True)
    results, lock = [], threading.Lock()

    def one(e):
        start, end = windows[e["id"]]
        docs = normalize_news(rows_for.get(e["ticker"], []), ticker=e["ticker"], start=start, cutoff=end, limit=8,
                              company_name=e.get("name"))
        rec = {"id": e["id"], "docs": len(docs)}
        if docs:
            names = name_variants(e.get("name"))
            state = {"move": {"direction": e["direction"], "size_pct": round(e["move"] * 100, 1),
                              "opened_with_gap_pct": None if e["gap"] is None else round(e["gap"] * 100, 1)},
                     "articles": [{"title": mask_text(d["title"], e["ticker"], names),
                                   "summary": mask_text(d["description"][:600], e["ticker"], names),
                                   "publisher": d["publisher"]} for d in docs]}
            s = requests.Session()
            p = jev(state, EVENT_Q, url, secret, s)
            if p:
                rec.update({k: (None if v is None else round(float(v), 4)) for k, v in p.items()})
        with lock:
            results.append(rec)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, events))
    json.dump({"schema": "jev-move-news.v1", "news_pages": pages_total, "rows": sorted(results, key=lambda r: r["id"])},
              open(out_path, "w"), indent=0)
    print("events done", len(results), "with news", sum(1 for r in results if r["docs"]),
          "jev", sum(1 for r in results if "EV01_explains" in r))


def run_doubt(url, secret, workers, out_path):
    ledger = json.loads((ROOT / "seed/narratives.json").read_text())
    today = date.today()
    first = today.replace(day=1)
    months = []
    for k in range(24, -1, -1):
        y, m = divmod(first.month - 1 - k, 12)
        months.append(date(first.year + y, m + 1, 1))
    results, lock = [], threading.Lock()

    def story(st):
        s = requests.Session()
        s.headers["User-Agent"] = "Mozilla/5.0 (narrative-shadow)"
        for m0 in months:
            m1 = min((m0 + timedelta(days=32)).replace(day=1), today + timedelta(days=1))
            heads = jn.headlines(st["news"], st["market"], m0, m1, s)
            rec = {"id": st["id"], "window": [m0.isoformat(), (m1 - timedelta(days=1)).isoformat()], "headlines": len(heads)}
            if len(heads) >= 3:
                p = jev(jn.state_for(st, heads, m0, m1), DOUBT_Q, url, secret, s)
                if p:
                    rec.update({k: (None if v is None else round(float(v), 4)) for k, v in p.items()})
            with lock:
                results.append(rec)
            time.sleep(1)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(story, ledger["narratives"]))
    json.dump({"schema": "jev-doubt.v1", "rows": sorted(results, key=lambda r: (r["id"], r["window"][0]))},
              open(out_path, "w"), indent=0)
    print("doubt done", len(results), "jev", sum(1 for r in results if "DB01_business_damage" in r))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["events", "doubt"])
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    url = os.environ.get("JEV_API_URL") or jn.DEFAULT_URL
    secret = os.environ["JEV_API_SECRET"]
    if a.mode == "events":
        run_events(url, secret, os.environ["MASSIVE_API_KEY"], a.workers, HERE / "move-news.json")
    else:
        run_doubt(url, secret, a.workers, HERE / "doubt.json")


if __name__ == "__main__":
    main()
