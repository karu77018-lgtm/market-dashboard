#!/usr/bin/env python3
"""Jev news tone per narrative (shadow only; never sets a stage).

For each story in seed/narratives.json, collect the headlines of a time window from
Google News RSS (title, publisher, date; text stays in memory, only counts, a hash and
Jev probabilities are written) and ask Jev the inline question set
jev-investment-engine/config/question-set-narrative-v1.json (persist=false, 3 runs).

  daily    : last 2 days of headlines -> data/jev-narrative.json (read by the Narrative tab).
             Runs after the Jev live shadow (refresh-jev-shadow.yml) with JEV_API_SECRET.
  backfill : monthly windows over the last 24 months -> research/narrative-2026-11/jev-backfill.json.
             Research. Run once on 2026-11-29 through a one-off GitHub Actions workflow with the owner's
             approval (the key lives only in GitHub Secrets); otherwise run locally with JEV_API_SECRET.
  headlines: backfill windows without Jev (counts only), to check coverage first.
The key is read from the environment and never printed or written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
QSET = ROOT / "jev-investment-engine/config/question-set-narrative-v1.json"
DEFAULT_URL = "https://jev-investment-engine.vercel.app/api/jev"
RSS = "https://news.google.com/rss/search"
MAX_HEADLINES = 20


def headlines(query: str, market: str, start: date, end: date, session: requests.Session) -> list[dict]:
    """Headlines published in [start, end) for one story (Google News search operators)."""
    hl, gl, ceid = ("ja", "JP", "JP:ja") if market == "JP" else ("en-US", "US", "US:en")
    q = f"{query} after:{start.isoformat()} before:{end.isoformat()}"
    for attempt in range(3):
        try:
            r = session.get(RSS, params={"q": q, "hl": hl, "gl": gl, "ceid": ceid}, timeout=20)
            if r.status_code == 200:
                break
        except requests.RequestException:
            pass
        time.sleep(2 + attempt * 3)
    else:
        return []
    out = []
    try:
        items = ET.fromstring(r.content).findall(".//item")
    except ET.ParseError:
        return []
    for it in items:
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        try:
            pub = parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if not title or not (start <= pub.date() < end):
            continue
        out.append({"title": title, "source": src, "date": pub.date().isoformat()})
    out.sort(key=lambda x: x["date"], reverse=True)
    seen, uniq = set(), []
    for h in out:
        k = h["title"].split(" - ")[0].lower()
        if k not in seen:
            seen.add(k)
            uniq.append(h)
    return uniq[:MAX_HEADLINES]


def state_for(story: dict, heads: list[dict], start: date, end: date) -> dict:
    return {"story": story["name"], "story_keywords": story["news"], "market": story["market"],
            "window": {"from": start.isoformat(), "to": (end - timedelta(days=1)).isoformat()},
            "headlines": [f'{h["date"]} | {h["title"]}' for h in heads]}


def ask_jev(state: dict, questions: dict, url: str, secret: str, session: requests.Session) -> dict | None:
    body = {"state": state, "questions": questions, "runs": 3, "persist": False, "responseMode": "json"}
    for attempt in range(3):
        try:
            r = session.post(url, headers={"Authorization": f"Bearer {secret}"}, json=body, timeout=120)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(2 ** attempt * 2, 20))
            continue
        if r.status_code != 200:
            print(f"Jev rejected {state['story']} (status={r.status_code})", file=sys.stderr)
            return None
        agg = (r.json() or {}).get("aggregate") or {}
        out = {}
        for q in questions:
            v = (agg.get(q) or {}).get("probabilityMean")
            out[q] = None if not isinstance(v, (int, float)) else round(min(1.0, max(0.0, float(v))), 4)
        return out
    return None


def digest(heads: list[dict]) -> str:
    return hashlib.sha256("\n".join(h["title"] for h in heads).encode()).hexdigest()[:16]


def row(story: dict, heads: list[dict], probs: dict | None) -> dict:
    r = {"name": story["name"], "market": story["market"], "headlines": len(heads), "titles_sha": digest(heads)}
    if probs:
        r.update({"support": probs.get("NAR01_support"), "weaken": probs.get("NAR02_weaken"),
                  "crowded": probs.get("NAR03_crowded"), "attention": probs.get("NAR04_attention")})
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["daily", "backfill", "headlines"])
    ap.add_argument("--out")
    ap.add_argument("--months", type=int, default=24)
    ap.add_argument("--only", help="comma-separated story ids")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    ledger = json.loads((ROOT / "seed/narratives.json").read_text(encoding="utf-8"))
    stories = [n for n in ledger["narratives"] if not a.only or n["id"] in a.only.split(",")]
    questions = json.loads(QSET.read_text(encoding="utf-8"))["questions"]
    url = os.environ.get("JEV_API_URL") or DEFAULT_URL
    secret = os.environ.get("JEV_API_SECRET", "")
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (narrative-shadow)"

    if a.mode == "daily":
        if not secret:
            print("JEV_API_SECRET missing", file=sys.stderr)
            return 2
        manifest = json.loads((ROOT / "latest-manifest.json").read_text())
        session_date = date.fromisoformat(manifest["session_date"])
        start, end = session_date - timedelta(days=1), session_date + timedelta(days=1)
        rows = {}
        for st in stories:
            heads = headlines(st["news"], st["market"], start, end, s)
            probs = ask_jev(state_for(st, heads, start, end), questions, url, secret, s) if len(heads) >= 3 else None
            rows[st["id"]] = row(st, heads, probs)
            time.sleep(1)
        out = {"schema": "jev-narrative.v1", "status": "shadow", "question_set": "jev-narrative-v1",
               "session": session_date.isoformat(), "window": [start.isoformat(), session_date.isoformat()],
               "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "narratives": rows}
        path = Path(a.out or ROOT / "data/jev-narrative.json")
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        ok = sum(1 for r in rows.values() if r.get("support") is not None)
        print(f"jev narrative: {ok}/{len(rows)} stories evaluated for {session_date}")
        return 0

    # backfill / headlines: monthly windows (24 full months + the current month so far), oldest first
    if a.mode == "backfill" and not secret:
        print("JEV_API_SECRET missing", file=sys.stderr)
        return 2
    import threading
    from concurrent.futures import ThreadPoolExecutor
    path = Path(a.out or ROOT / "research/narrative-2026-11/jev-backfill.json")
    done = json.loads(path.read_text()) if path.exists() else {"schema": "jev-narrative-backfill.v1", "rows": []}
    done["question_set"] = "jev-narrative-v1"
    have = {(r["id"], r["window"][0]) for r in done["rows"] if r.get("evaluation") == "backfill-monthly" or a.mode == "headlines"}
    done["rows"] = [r for r in done["rows"] if (r["id"], r["window"][0]) in have]
    today = date.today()
    first = today.replace(day=1)
    months = []
    for k in range(a.months, -1, -1):
        y, m = divmod(first.month - 1 - k, 12)
        months.append(date(first.year + y, m + 1, 1))
    lock = threading.Lock()

    def one_story(st: dict) -> str:
        ss = requests.Session()
        ss.headers["User-Agent"] = "Mozilla/5.0 (narrative-shadow)"
        for m0 in months:
            m1 = min((m0 + timedelta(days=32)).replace(day=1), today + timedelta(days=1))
            if (st["id"], m0.isoformat()) in have:
                continue
            heads = headlines(st["news"], st["market"], m0, m1, ss)
            probs = None
            if a.mode == "backfill" and len(heads) >= 3:
                probs = ask_jev(state_for(st, heads, m0, m1), questions, url, secret, ss)
            r = row(st, heads, probs)
            r.update({"id": st["id"], "window": [m0.isoformat(), (m1 - timedelta(days=1)).isoformat()],
                      "evaluation": "backfill-monthly" if probs else "headlines-only"})
            with lock:
                done["rows"].append(r)
            time.sleep(1.0)
        with lock:
            done["rows"].sort(key=lambda r: (r["id"], r["window"][0]))
            path.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        return st["id"]

    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
        for sid in ex.map(one_story, stories):
            print(sid, "done", flush=True)
    ok = sum(1 for r in done["rows"] if r.get("evaluation") == "backfill-monthly")
    print(f"rows {len(done['rows'])}, evaluated by Jev {ok}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
