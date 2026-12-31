"""Public track record of the new swing rule (forward, point-in-time).

Display + ledger only; no trading rule changes.

Ledger (track-record/signals.json, committed with the page and archived):
* sessions[day]: the 本命 of that session as first published, frozen.  A run
  whose swing card is missing records an input failure and does NOT freeze an
  empty list; a later good run of the same session becomes the first record.
  Later different lists only update ``latest`` / ``revisions``.
  ``blocked`` (from 2026-12-17) keeps the 条件OKだが買わない rows of the same first
  publication with the reason (週足SARベア / HL寄り / 決算が近い / 地合い停止); ``regime_only`` marks a
  name that was a 本命 except for the 新規停止.  Sessions before that were filled once
  from the published page history (``blocked_source``).
* trades["day:TICKER"]: the execution state of every frozen 本命, advanced one
  bar at a time on each daily refresh and never recomputed from the chart
  window.  Closed trades are final; a ticker that later leaves the data keeps
  its last state and is marked stale.

Execution (all at prices a reader could actually get, the list being published
after the close):
* entry at the next session's open; stop = entry x 0.92
* a gap at/below the stop exits at that open; otherwise a low at/below the stop
  exits at the stop
* a close below the 21-EMA of lows is confirmed at the close and exits at the
  NEXT open ("売り待ち" until then)
* 買い増し: a close at entry x 1.10 / 1.20 (rounded to 1e-9) buys the SAME AMOUNT
  as the first purchase at the next open (unless that open exits)
* QQQ is measured over exactly the same execution timestamps (open->open,
  open->stop-day close, or open->latest close)
No fees, slippage or taxes.  Each 本命 is one independent signal here.

The headline record is the rule run as the actual portfolio (track_portfolio.py:
5 slots, 20% sizing, same-amount adds up to 40%, idle money in the TQQQ-rule sleeve at the
published share), stored under ledger["portfolio"] and advanced the same way.
"""
from __future__ import annotations

import copy
import html
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

import track_portfolio as tp
import tqqq_rule
from swing_allocation import (RULE_ID, MAX_NAMES, EFFECTIVE_DATE, INITIAL_LABEL, SIZE_FROM, SIZE_LABEL, SLEEVE_NORMAL, SLEEVE_WEAK,
                              SLEEVE_NEAR_HIGH, STOCK_CAP_LABEL, STOCK_CAP_NOW_LABEL, add_allowed, range_ratio)

LEDGER = Path("track-record/signals.json")
SCHEMA = "mc57-track-record.2"
OLD_SCHEMAS = ("mc57-track-record.1",)
TAB_ID = "t-record"
TAB_LABEL = "成績"
STOP = 0.08
ADDS = (0.10, 0.20)
ALPHA = 2 / 22  # 21-EMA, adjust=False
SEC_RE = re.compile(r'<div class="sw-sec[^"]*"><span>([^<]+)<small>.*?</span>'
                    r'(?:<button class="cp" data-tk="([^"]*)")?', re.S)


class LedgerError(RuntimeError):
    """The ledger exists but cannot be trusted; never overwrite it."""


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def published_best(text: str) -> tuple[str, list[str]]:
    """("ok", tickers) when the swing card and its 本命 header exist, else (reason, [])."""
    start = text.find('id="mc57-swing-screener"')
    if start < 0:
        return "no_card", []
    card = text[start:text.find("</section>", start)]
    for m in SEC_RE.finditer(card):
        if m.group(1).strip() == "本命":
            return "ok", [t.strip().upper() for t in (m.group(2) or "").split(",") if t.strip()]
    return "no_section", []


WAIT_RE = re.compile(r'<details class="sw-fold"><summary><span>条件OKだが買わない.*?</details>', re.S)
WAIT_ROW_RE = re.compile(r'<div class="sw-w" data-tkone="([^"]+)">(.*?)(?=<div class="sw-w" |</details>)', re.S)


def published_blocked(text: str) -> list[dict]:
    """The 条件OKだが買わない rows of the swing card, each with why it was not bought.

    why: 週足SARベア / HL寄り / 決算が近い (the row's own chips) and 地合い停止 (the card's regime is not on,
    or the guard is on).  regime_only=True marks a row that is a 本命 in every other respect
    and was held back only by the 新規停止 (e.g. MRNA on 2026-12-08)."""
    start = text.find('id="mc57-swing-screener"')
    if start < 0:
        return []
    card = text[start:text.find("</section>", start)]
    m = WAIT_RE.search(card)
    if not m:
        return []
    stopped = card_regime(text) != "on" or card_guard(text)
    rows = []
    for t, body in WAIT_ROW_RE.findall(m.group(0)):
        chips = re.sub(r"<[^>]+>", " ", body)
        why = [w for w in ("週足SARベア", "HL寄り") if w in chips] + (["決算が近い"] if 'data-er="near"' in body else [])
        rows.append({"t": t.strip().upper(), "why": why + (["地合い停止"] if stopped else []),
                     "regime_only": bool(stopped and not why)})
    return rows


def card_size(text: str) -> float | None:
    """First-buy share the 本命 card published (None on cards from before 2026-12-28)."""
    m = re.search(r'id="mc57-swing-screener"[^>]*data-size="([0-9.]+)"', text)
    return float(m.group(1)) if m else None


def card_guard(text: str) -> bool:
    m = re.search(r'id="mc57-swing-screener"[^>]*data-guard="([a-z]+)"', text)
    return bool(m and m.group(1) == "on")


def card_regime(text: str) -> str | None:
    m = re.search(r'id="mc57-swing-screener"[^>]*data-regime="([a-z]+)"', text)
    return m.group(1) if m else None


def new_ledger() -> dict[str, Any]:
    return {"schema": SCHEMA, "rule": RULE_ID, "sessions": {}, "trades": {}, "failures": []}


def load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return new_ledger()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LedgerError(f"ledger unreadable: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("sessions"), dict):
        raise LedgerError("ledger has no sessions object")
    if data.get("schema") in OLD_SCHEMAS:
        data["schema"] = SCHEMA
        data.setdefault("trades", {})
        data.setdefault("failures", [])
    if data.get("schema") != SCHEMA:
        raise LedgerError(f"unknown ledger schema {data.get('schema')!r}")
    data.setdefault("trades", {})
    data.setdefault("failures", [])
    return data


def save(ledger: dict, path: Path) -> None:
    """Atomic write (temp file + rename) so a crash never leaves half a ledger."""
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = json.dumps(ledger, ensure_ascii=False, indent=1) + "\n"
    json.loads(blob)  # never write something we cannot read back
    fd, tmp = tempfile.mkstemp(prefix=".signals-", dir=str(path.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(blob)
    os.replace(tmp, path)


def record(ledger: dict, text: str, session: str, closes: dict[str, float], now: str | None = None,
           r189: dict[str, float] | None = None) -> dict:
    """Freeze (or revise) the session's 本命 in ``ledger`` (in place)."""
    now = now or now_utc()
    status, best = published_best(text)
    entry = ledger["sessions"].get(session)
    if status != "ok":
        ledger["failures"].append({"session": session, "at": now, "reason": status})
        ledger["failures"] = ledger["failures"][-200:]
        return ledger
    rows = [{"t": t, "close": closes.get(t), "r189": (r189 or {}).get(t)} for t in best]
    blocked = [{**b, "close": closes.get(b["t"])} for b in published_blocked(text)]
    if entry is None:
        ledger["sessions"][session] = {"recorded_at": now, "best": rows, "regime": card_regime(text),
                                       "qqq_pct": tp.published_qqq_pct(text), "guard": card_guard(text), "rule": RULE_ID if session >= EFFECTIVE_DATE else (ledger.get("rule") if ledger.get("rule") != RULE_ID else "pre-v4-unversioned"), "revisions": 0,
                                       "blocked": blocked}
        if card_size(text) is not None and session >= SIZE_FROM:
            ledger["sessions"][session]["size"] = card_size(text)
        return _tidy(ledger)
    if "blocked" not in entry:  # sessions frozen before 2026-12-17 had no 買わない list: add it once
        entry["blocked"] = blocked
    if [r["t"] for r in entry.get("latest", entry["best"])] != best:
        entry["latest"] = rows
        entry["revisions"] = int(entry.get("revisions", 0)) + 1
        entry["revised_at"] = now
    return _tidy(ledger)


def _tidy(ledger: dict) -> dict:
    ledger["sessions"] = dict(sorted(ledger["sessions"].items()))
    ledger["start"] = min(ledger["sessions"])
    return ledger


def _f(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _reached(close: float, entry: float, level: float) -> bool:
    return round(close / entry - 1, 9) >= level


def advance(state: dict, bars: pd.DataFrame | None, qqq: dict[str, dict]) -> dict:
    """Move one trade forward through bars after state['last_day'].  Closed trades are final."""
    if state.get("closed"):
        return state
    if bars is None or bars.empty:
        state["stale"] = True
        return state
    bars = bars.sort_index()
    dates = [d.strftime("%Y-%m-%d") for d in bars.index]
    session = state["session"]
    if "ema" not in state:
        if session not in dates:
            state["stale"] = True
            return state
        i = dates.index(session)
        lows = bars["low"].iloc[:i + 1].astype(float)
        state["ema"] = float(lows.ewm(span=21, adjust=False).mean().iloc[-1])
        state["last_day"] = session
    state.pop("stale", None)
    last_day = state["last_day"]
    ratio = range_ratio(bars["high"].astype(float), bars["low"].astype(float)) if "high" in bars else None
    for k, day in enumerate(dates):
        if day <= last_day:
            continue
        o, lo, c = (_f(bars[col].iloc[k]) for col in ("open", "low", "close"))
        if o is None or lo is None or c is None:
            state["stale"] = True
            break
        q = qqq.get(day) or {}
        state["days"] = int(state.get("days", 0)) + 1
        if state["status"] == "約定待ち":
            state.update({"status": "保有中", "entry_day": day, "entry": o, "stop": o * (1 - STOP),
                          "shares": 1 / o, "invested": 1.0, "adds": 0, "triggered": [], "pending_add": 0,
                          "pending_exit": False, "qqq_in": _f(q.get("open"))})
        else:
            if state.get("pending_exit"):
                _close(state, day, o, "安値21EMA割れ（翌始値）", _f(q.get("open")))
                break
            if o <= state["stop"]:
                _close(state, day, o, "損切り（窓）", _f(q.get("open")))
                break
            for _ in range(int(state.get("pending_add", 0))):
                state["shares"] += 1 / o
                state["invested"] += 1.0
                state["adds"] += 1
            state["pending_add"] = 0
        if lo <= state["stop"]:
            _close(state, day, state["stop"], "損切り −8%", _f(q.get("close")))
            break
        state["ema"] = ALPHA * lo + (1 - ALPHA) * state["ema"]
        state.update({"last_day": day, "last": c, "qqq_last": _f(q.get("close"))})
        if c < state["ema"]:
            state["pending_exit"] = True
            state["status"] = "売り待ち（21EMA割れ）"
            continue
        for n, lvl in enumerate(ADDS):
            if n not in state["triggered"] and _reached(c, state["entry"], lvl):
                state["triggered"].append(n)
                if add_allowed(day, _f(ratio.iloc[k]) if ratio is not None else None):
                    state["pending_add"] = int(state.get("pending_add", 0)) + 1
    return state


def _close(state: dict, day: str, price: float, reason: str, qqq_out: float | None) -> None:
    state.update({"closed": True, "status": reason, "exit_day": day, "exit": price, "last_day": day,
                  "last": price, "qqq_out": qqq_out, "pending_add": 0, "pending_exit": False})


def metrics(state: dict) -> dict:
    """Display numbers from a stored state (no recomputation from bars)."""
    out = {"ticker": state["ticker"], "session": state["session"], "status": state["status"],
           "closed": bool(state.get("closed")), "stale": bool(state.get("stale"))}
    entry = state.get("entry")
    if entry is None:
        return out
    px = state["exit"] if state.get("closed") else state.get("last", entry)
    out.update({"entry_day": state["entry_day"], "entry": entry, "last": px, "adds": state.get("adds", 0),
                "ret": px / entry - 1, "ret_add": state["shares"] * px / state["invested"] - 1})
    q0 = state.get("qqq_in")
    q1 = state.get("qqq_out") if state.get("closed") else state.get("qqq_last")
    if q0 and q1:
        out["qqq"] = q1 / q0 - 1
    end = state.get("exit_day") or state.get("last_day")
    out["end"] = end
    out["days"] = state.get("days")
    return out


def advance_all(ledger: dict, frame: pd.DataFrame, qqq: dict[str, dict]) -> None:
    by_ticker = {t: g.set_index("date")[["open", "high", "low", "close"]] for t, g in frame.groupby("ticker")}
    for session, entry in ledger["sessions"].items():
        for row in entry.get("best", []):
            key = f"{session}:{row['t']}"
            state = ledger["trades"].get(key) or {"ticker": row["t"], "session": session, "status": "約定待ち"}
            advance(state, by_ticker.get(row["t"]), qqq)
            ledger["trades"][key] = state


def returns_189(frame: pd.DataFrame, session: str) -> dict[str, float]:
    """189-session return at ``session`` (the RS189 order used when slots are short)."""
    out: dict[str, float] = {}
    sub = frame[frame["date"] <= pd.Timestamp(session)].sort_values("date")
    for t, g in sub.groupby("ticker"):
        c = g["close"].astype(float).dropna()
        if len(c) > 189 and g["date"].iloc[-1] == pd.Timestamp(session) and c.iloc[-190] > 0:
            out[str(t)] = round(float(c.iloc[-1] / c.iloc[-190] - 1), 6)
    return out


def qqq_bars(path: Path) -> dict[str, dict]:
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["series"]["QQQ"]
    except Exception:
        return {}
    return {str(r["date"])[:10]: {"open": r.get("open"), "close": r.get("close")} for r in rows if r.get("date")}


def _p(v: float | None) -> str:
    if v is None:
        return "—"
    color = "#c62828" if v < 0 else "#18813d" if v > 0 else "#565243"
    return f'<span style="color:{color}">{v:+.1%}</span>'.replace("-", "−")


def _median(xs: list[float]) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def summary(trades: list[dict]) -> dict:
    done = [t for t in trades if t.get("closed") and "ret" in t]
    live = [t for t in trades if not t.get("closed") and "ret" in t]
    allt = done + live
    rel = [t["ret"] - t["qqq"] for t in allt if "qqq" in t]
    mean = lambda xs: sum(xs) / len(xs) if xs else None
    return {
        "signals": len(trades), "closed": len(done), "open": len(live),
        "win": (sum(t["ret"] > 0 for t in done) / len(done)) if done else None,
        "avg": mean([t["ret"] for t in done]), "median": _median([t["ret"] for t in done]),
        "avg_add": mean([t["ret_add"] for t in done]),
        "days": mean([t["days"] for t in done if t.get("days")]),
        "vs_qqq": mean(rel), "vs_qqq_n": len(rel),
    }


STYLE = ('<style id="track-record-style">'
         f'#{TAB_ID} .tr-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:8px 0}}'
         f'#{TAB_ID} .tr-grid div{{background:#f2f1ee;border:1px solid #e3e1db;border-radius:10px;padding:8px;text-align:center}}'
         f'#{TAB_ID} .tr-grid i{{display:block;font-style:normal;font-size:11px;color:#575242}}'
         f'#{TAB_ID} .tr-grid b{{font-size:17px;font-variant-numeric:tabular-nums}}'
         f'#{TAB_ID} .tr-wrap{{max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}}'
         f'#{TAB_ID} table{{width:100%;border-collapse:collapse;font-size:12px;min-width:560px}}'
         f'#{TAB_ID} th,#{TAB_ID} td{{border-bottom:1px solid #e0ddd5;padding:5px 6px;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}}'
         f'#{TAB_ID} th{{font-size:10.5px;color:#706e64}}#{TAB_ID} td:first-child,#{TAB_ID} th:first-child{{text-align:left}}'
         f'#{TAB_ID} .tr-note{{font-size:11px;color:#706e64;line-height:1.6;margin-top:8px}}'
         f'#{TAB_ID} .tr-h{{font-size:12.5px;font-weight:800;margin:12px 0 4px}}'
         f'#{TAB_ID} .tr-none{{text-align:center !important;color:#706e64}}'
         f'#{TAB_ID} .tr-empty{{font-size:12px;background:#f2f1ee;border:1px dashed #d6d3ca;border-radius:10px;padding:10px;margin:8px 0;color:#565243}}'
         f'#{TAB_ID} .tr-spark{{width:100%;height:80px;display:block;margin-top:6px}}'
         f'#{TAB_ID} .tr-legend{{display:flex;flex-wrap:wrap;gap:2px 12px;font-size:11px;color:#706e64}}'
         f'#{TAB_ID} .tr-range{{flex-basis:100%}}'
         f'#{TAB_ID} .tr-pf table{{min-width:0;font-size:11.5px}}#{TAB_ID} .tr-pf td,#{TAB_ID} .tr-pf th{{padding:5px 4px}}'
         f'#{TAB_ID} .tr-more{{margin-top:12px}}#{TAB_ID} .tr-more summary{{font-size:12.5px;font-weight:700;cursor:pointer}}'
         f'#{TAB_ID} .tr-sec{{font-size:14px;font-weight:800;margin:18px 0 4px;padding-top:10px;border-top:1px solid #e0ddd5;color:#1b1a18}}'
         f'#{TAB_ID} .tr-bt{{width:100%;height:auto;display:block;margin-top:6px}}'
         f'#{TAB_ID} .tr-sub{{font-size:10.5px;color:#8a877c;font-weight:400}}'
         f'#{TAB_ID} .tr-alt table{{min-width:0;font-size:11.5px}}#{TAB_ID} .tr-alt td,#{TAB_ID} .tr-alt th{{padding:5px 4px}}'
         f'#{TAB_ID} .tr-alt td:first-child{{white-space:normal;text-align:left;max-width:52vw}}'
         f'#{TAB_ID} .tr-alt tr.cur td{{font-weight:800;background:rgba(34,197,94,.10)}}'
         f'#{TAB_ID} .tr-alt tr.grp td{{font-size:10.5px;color:#706e64;font-weight:700;background:#f2f1ee;text-align:left}}'
         f'#{TAB_ID} ul.tr-why{{margin:6px 0 0 18px;padding:0;font-size:12px;line-height:1.65;color:#3d3a32}}'
         f'#{TAB_ID} .tr-two{{grid-template-columns:repeat(2,minmax(0,1fr))}}'
         f'#{TAB_ID} .tr-ctx{{font-size:12.5px;line-height:1.6;border-radius:10px;padding:8px 10px;margin:6px 0;background:#f2f1ee;border:1px solid #e3e1db;color:#3d3a32}}'
         f'#{TAB_ID} .tr-ctx b{{display:inline-block;margin-right:8px;font-size:13.5px}}'
         f'#{TAB_ID} .tr-ctx-bad{{background:#f6e3dc;border-color:#e3b4a3;color:#8a2f1d}}'
         f'#{TAB_ID} .tr-ctx-low{{background:#f7efd9;border-color:#e3d3a0;color:#6b5210}}'
         f'#{TAB_ID} .tr-ctx-good{{background:rgba(34,197,94,.10);border-color:#b9dcc4;color:#18613a}}'
         f'#{TAB_ID} .tr-warn{{font-size:11.5px;background:#f6e3dc;color:#8a2f1d;border:1px solid #e3b4a3;border-radius:8px;padding:6px 9px;margin:6px 0}}'
         f'body:has(#{TAB_ID}:target) nav a.tabx{{background:#ebeae5;color:#5a5850;border-color:#575342}}'
         f'body:has(#{TAB_ID}:target) nav a[href="#{TAB_ID}"]{{background:#3774d3;color:#f1f0ef;border-color:#eef3fb}}'
         '</style>')


def _spark(equity: list) -> str:
    pts = [(d, v, q) for d, v, q in equity if v is not None]
    if len(pts) < 2:
        return ""
    q0 = pts[0][2]
    qs = [q / q0 if q0 and q else None for _, _, q in pts]
    vals = [v for _, v, _ in pts] + [q for q in qs if q is not None]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 0.01
    w, h = 320, 70
    xy = lambda i, v: f"{i * w / (len(pts) - 1):.1f},{h - (v - lo) / span * (h - 6) - 3:.1f}"
    line = lambda seq: " ".join(xy(i, v) for i, v in enumerate(seq) if v is not None)
    return (f'<svg class="tr-spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" '
            f'aria-label="ルール運用とQQQの推移"><polyline fill="none" stroke="#9a978c" stroke-width="1.5" '
            f'points="{line(qs)}"/><polyline fill="none" stroke="#3774d3" stroke-width="2" '
            f'points="{line([v for _, v, _ in pts])}"/></svg>'
            f'<div class="tr-legend"><span style="color:#3774d3">━ ルール運用</span>'
            f'<span style="color:#9a978c">━ QQQ（持ちっぱなし）</span>'
            f'<span class="tr-range">{e_(pts[0][0])} 〜 {e_(pts[-1][0])}</span></div>')


def e_(v: Any) -> str:
    return html.escape(str(v))


def sleeve_label(pf: dict) -> str:
    return "余剰資金のTQQQルール枠" if pf.get("sleeve") == tp.SLEEVE else "余剰資金のQQQ"


SHORT_REASON = {"安値21EMA割れ（翌始値）": "21EMA割れ", "損切り（窓）": "損切り（窓）", "損切り −8%": "損切り"}


PENDING_HTML = (f'<div class="tr-empty">最大{MAX_NAMES}銘柄・初回{INITIAL_LABEL}の現行ルールは、{EFFECTIVE_DATE}以降に初めて公開した本命から別集計します。'
                '旧ルールの記録は保存し、新ルールの過去実績として計算し直しません。</div>')


def prepare_portfolio(ledger: dict) -> dict | None:
    """Start a separate forward series at the first newly frozen current-rule session.

    Preserve every old position, mark and signal. No backfill, forced liquidation,
    or splicing unlike portfolios into one return series. Same-session reruns cannot
    convert an already frozen legacy signal into a new-rule signal.
    """
    pf = ledger.get("portfolio")
    if pf and pf.get("rule") in (RULE_ID, *tp.PREVIOUS_RULE_IDS) and pf.get("sleeve") == tp.SLEEVE:
        return pf  # a v5 series continues under v6 (tp.advance re-tags it); nothing is archived
    starts = sorted(d for d, v in ledger.get("sessions", {}).items()
                    if d >= EFFECTIVE_DATE and v.get("rule") == RULE_ID)
    if not starts:
        return None
    start = starts[0]
    if pf:
        ledger.setdefault("portfolio_history", []).append({
            "rule": pf.get("rule", ledger.get("rule", "legacy")),
            "archived_at_session": start, "portfolio": copy.deepcopy(pf)})
    pf = tp.new_portfolio(start)
    ledger["portfolio"] = pf
    ledger["rule"] = RULE_ID
    ledger["allocation_transition"] = {"first_signal_session": start, "rule": RULE_ID,
                                        "method": "separate-forward-series"}
    return pf


def history_html(ledger: dict) -> str:
    """Old-rule records, kept unchanged for reference (one collapsed block)."""
    history = list(ledger.get("portfolio_history", []))
    pf = ledger.get("portfolio")
    if pf and (pf.get("rule") not in (RULE_ID, *tp.PREVIOUS_RULE_IDS) or pf.get("sleeve") != tp.SLEEVE):
        history.append({"rule": pf.get("rule", ledger.get("rule", "legacy")), "portfolio": pf})
    if not history:
        return ""
    body = "".join(
        f'<div class="tr-note">{e_(h["portfolio"].get("start", "—"))}〜{e_(h["portfolio"].get("last_day", "—"))}・'
        f'最大{h["portfolio"].get("max_names", 6)}銘柄・{e_(sleeve_label(h["portfolio"]))}。更新は停止しています。</div>'
        + portfolio_html(h["portfolio"]) for h in history)
    return '<details class="tr-more"><summary>旧ルールの記録（参考）</summary>' + body + '</details>'



START_MIN_DAYS = 20  # a shorter record is too noisy to judge


def start_rank(days: int, ret: float) -> dict | None:
    """Where a return ``ret`` after ``days`` sessions sits among the backtest's fresh starts
    (backtest_summary.START_ENVELOPE; values interpolated between the stored horizons).
    Display only.  None outside the stored horizons or for a record shorter than START_MIN_DAYS."""
    import backtest_summary as bt
    hs = sorted(bt.START_ENVELOPE)
    if days < max(START_MIN_DAYS, hs[0]) or days > hs[-1]:
        return None
    lo, hi = max(h for h in hs if h <= days), min(h for h in hs if h >= days)
    w = 0.0 if hi == lo else (days - lo) / (hi - lo)
    (n0, m0, q0), (n1, m1, q1) = bt.START_ENVELOPE[lo], bt.START_ENVELOPE[hi]
    qv = [a + (b - a) * w for a, b in zip(q0, q1)]
    r, qs = ret * 100, bt.START_Q
    if r < qv[0]:
        pct = None  # below the lowest stored percentile
    elif r >= qv[-1]:
        pct = float(qs[-1])
    else:
        k = max(i for i in range(len(qv) - 1) if qv[i] <= r)
        span = qv[k + 1] - qv[k]
        pct = qs[k] + (qs[k + 1] - qs[k]) * ((r - qv[k]) / span if span > 0 else 0.0)
    if pct is None or pct < 1:
        label, cls = "想定外に悪い", "bad"
    elif pct < 10:
        label, cls = "想定の下限", "low"
    elif pct > 90:
        label, cls = "想定より良い", "good"
    else:
        label, cls = "想定内", "ok"
    if pct is None:
        where = f"下位{qs[0]:g}%未満"
    elif pct >= qs[-1]:
        where = f"上位{100 - qs[-1]:g}%以内"
    elif pct < 50:
        where = f"下から{pct:.1f}%の位置" if pct < 10 else f"下から{pct:.0f}%の位置"
    else:
        where = f"上から{100 - pct:.0f}%の位置"
    return {"pct": pct, "label": label, "cls": cls, "where": where, "n": min(n0, n1),
            "median": qv[qs.index(50)], "p5": qv[qs.index(5)], "worst": m0 + (m1 - m0) * w}


def loss_split(pf: dict) -> tuple[float, float] | None:
    """(stocks, idle money) share of the record's result, in units of the starting capital.

    Stocks = the closed trades plus the open positions' unrealized result; idle money (the
    sleeve; cash earns 0%) = the rest.  None when stocks were ever sold pro rata (守りモード
    trims are not in the trade list, so the split would be wrong)."""
    eq = [e for e in pf.get("equity", []) if e[1] is not None]
    if len(eq) < 2 or pf.get("trims"):
        return None
    stock = (sum(c["pnl"] for c in pf.get("closed", []))
             + sum(p["shares"] * p["last"] - p["invested"] for p in pf.get("positions", {}).values()))
    return stock, eq[-1][1] - eq[0][1] - stock


def context_html(pf: dict) -> str:
    """Reading aids under the live record: is it inside what the backtest's fresh starts did,
    and did the result come from the stocks or from the idle-money sleeve.  Display only."""
    import backtest_summary as bt
    st = tp.stats(pf)
    out = ""
    rank = start_rank(st.get("days", 0), st["ret"]) if "ret" in st else None
    if rank:
        seg = "記録の最初は旧ルールなので、厳密な比較ではありません。" if _segment_note(pf) else ""
        out += (
            '<div class="tr-h">想定とのくらべ</div>'
            f'<div class="tr-ctx tr-ctx-{rank["cls"]}"><b>{rank["label"]}</b>開始から{st["days"]}営業日で{_sn(st["ret"] * 100)}。'
            f'過去検証で同じ日数だけ運用した{rank["n"]:,}通りの{rank["where"]}。</div>'
            f'<div class="tr-note" style="margin-top:2px">過去検証＝{bt.START_PERIOD}の1日おきに新しく始めた場合（今のルール・翌営業日の寄りで売買）。'
            f'同じ日数での中央値{_sn(rank["median"])}・下位5%{_sn(rank["p5"])}・最悪{_sn(rank["worst"])}。{seg}</div>')
        if rank["cls"] in ("bad", "low") and st["ret"] <= -0.10:
            n, eps, later = bt.START_BAD
            parts = "、".join(f'{d}営業日後は中央値{_sn(m)}（開始時の資産を上回ったのは{up}%・最悪{_sn(wr)}）'
                             for d, (m, up, wr) in sorted(later.items()))
            out += (f'<div class="tr-note" style="margin-top:2px">開始後30営業日で−10%以下だった{n}通り（{eps}局面）のその後：{parts}。'
                    '将来も同じとは限りません。</div>')
    split = loss_split(pf)
    if split:
        stock, idle = split
        name = "TQQQルール枠" if pf.get("sleeve") == tp.SLEEVE else "QQQ"
        eps, sk, sv, more, none = bt.LOSS_SPLIT
        past = (f'過去検証で30営業日に10%以上負けた{eps}局面の平均は個別株{_n(sk)}・余剰資金{_n(sv)}で、'
                f'余剰資金の負けのほうが大きかったのは{more}局面。') if stock + idle < 0 else ""
        out += (
            '<div class="tr-h">どこで増減したか</div>'
            f'<div class="tr-grid tr-two"><div><i>個別株</i><b>{_p(stock)}</b></div>'
            f'<div><i>余剰資金（{name}）</i><b>{_p(idle)}</b></div></div>'
            '<div class="tr-note" style="margin-top:2px">開始時の資産を100%とした増減。個別株＝確定した売買と保有中の損益の合計、'
            f'余剰資金＝残り（現金は金利0%）。{past}</div>')
    return out


def _fold_context(ctx: str) -> str:
    """The reading aids fold away; the summary keeps the verdict (e.g. 想定の範囲外)."""
    if not ctx:
        return ""
    import fold
    m = re.search(r'<div class="tr-ctx[^"]*"><b>(.*?)</b>', ctx)
    title = "・".join(re.findall(r'<div class="tr-h">(.*?)</div>', ctx)) or "くわしく"
    return fold.sub("record-context", title, m.group(1) if m else "", ctx)


def portfolio_html(pf: dict | None, pending: bool = False, context: bool = False) -> str:
    if pending:
        return PENDING_HTML
    if not pf or len(pf.get("equity", [])) < 2:
        start = (pf or {}).get("start")
        when = f"{e_(start)}の本命を" if start else "最初に記録した本命を"
        return (f'<div class="tr-empty">{when}翌営業日の始値で買うところから始まります。'
                '次の更新から資産の推移・保有・売買が表示されます。</div>')
    st = tp.stats(pf)
    eq_last = pf["equity"][-1][1]
    fmt = lambda v, f: "—" if v is None else f(v)
    grid = "".join(f"<div><i>{k}</i><b>{v}</b></div>" for k, v in (
        ("ルール運用", _p(st.get("ret"))), ("QQQ（同期間）", _p(st.get("qqq"))),
        ("QQQとの差", _p(st["ret"] - st["qqq"]) if "qqq" in st and "ret" in st else "—"),
        ("最大DD", _p(st.get("dd"))), (f"保有（最大{pf.get('max_names', 6)}）", f"{st['names']}銘柄"),
        ("株の比率", fmt(st.get("stock_share"), lambda v: f"{v:.0%}")),
        ("確定した売買", f"{st['closed']}件"), ("勝率（確定）", fmt(st.get("win"), lambda v: f"{v:.0%}")),
        (sleeve_label(pf), f"{pf.get('qqq_pct', tp.DEFAULT_QQQ_PCT)}%"),
    ))
    hold = sorted(pf.get("positions", {}).items(), key=lambda kv: -kv[1]["shares"] * kv[1]["last"])
    hrows = "".join(
        f'<tr><td><b data-tkone="{e_(t)}">{e_(t)}</b></td><td>{e_(p["entry_day"][5:].replace("-", "/"))}</td>'
        f'<td>{_p(p["shares"] * p["last"] / p["invested"] - 1)}</td><td>{p["adds"]}</td>'
        f'<td>{p["shares"] * p["last"] / eq_last:.0%}</td>'
        f'<td>{"売り待ち" if p.get("pending_exit") else "買い増し待ち" if p.get("pending_add") else "保有中"}'
        f'{"（データ途絶）" if p.get("stale") else ""}</td></tr>' for t, p in hold
    ) or '<tr><td colspan="6" class="tr-none">保有なし</td></tr>'
    crows = "".join(
        f'<tr><td><b data-tkone="{e_(c["t"])}">{e_(c["t"])}</b></td><td>{e_(c["entry_day"][5:].replace("-", "/"))}</td>'
        f'<td>{e_(c["exit_day"][5:].replace("-", "/"))}</td><td>{_p(c["ret"])}</td>'
        f'<td>{c["days"]}</td><td>{e_(SHORT_REASON.get(c["reason"], c["reason"]))}</td></tr>'
        for c in reversed(pf.get("closed", [])[-40:])
    ) or '<tr><td colspan="6" class="tr-none">まだありません</td></tr>'
    skipped = pf.get("skipped", [])
    skip = ""
    if skipped:
        recent = "、".join(f'{e_(x["t"])}（{e_(x["why"])}）' for x in skipped[-8:])
        skip = f'<div class="tr-note">買えなかった本命 {len(skipped)}件。直近：{recent}</div>'
    return (
        f'<div class="tr-grid">{grid}</div>' + _spark(pf["equity"])
        + (_fold_context(context_html(pf)) if context else "")
        + '<div class="tr-h">保有中</div><div class="tr-wrap tr-pf"><table><tr><th>銘柄</th><th>買った日</th>'
        f'<th>損益</th><th>増し</th><th>資金比</th><th>状態</th></tr>{hrows}</table></div>'
        '<div class="tr-h">確定した売買</div><div class="tr-wrap tr-pf"><table><tr><th>銘柄</th><th>買い</th><th>売り</th>'
        f'<th>損益</th><th>日数</th><th>理由</th></tr>{crows}</table></div>'
        '<div class="tr-note">損益は買い増し込み。増し＝買い増し回数、資金比＝資産全体に占める割合。</div>' + skip
    )


def _segment_note(pf: dict) -> str:
    """Which rule each part of a carried series used (v5 until the v6 cutover)."""
    if str(pf.get("start", "")) >= EFFECTIVE_DATE or pf.get("rule") not in (RULE_ID, *tp.PREVIOUS_RULE_IDS) \
            or pf.get("sleeve") != tp.SLEEVE:
        return ""
    return (f'{EFFECTIVE_DATE}の公開分より前は旧ルール（株の上限なし・余剰資金の枠50%）、'
            f'それ以後は現行ルール（個別株は総資産の{STOCK_CAP_LABEL}まで・枠60%、10月29日の公開分は50%、10月30日の公開分から好調{SLEEVE_NORMAL}%・不調{SLEEVE_WEAK}%、12月28日の公開分から株は{STOCK_CAP_NOW_LABEL}まで・高値圏の不調は{SLEEVE_NEAR_HIGH}%）で同じ記録を続けています。')


def current_inventory_html(ledger: dict) -> str:
    """The one current-rule series: the saved five-name model, else the forward series."""
    pf = ledger.get("modeled_portfolio")
    if pf:
        r = pf.get("reconstruction") or {}
        note = (f'<div class="tr-note">{e_(pf.get("start", ""))}〜{e_(r["as_of"])}は公開済みの本命に当時のルールを当てはめた再計算、'
                f'その翌営業日からは毎日の記録です。{_segment_note(pf)}</div>') if r.get("as_of") else ""
        return note + portfolio_html(pf, context=True)
    pf = ledger.get("portfolio")
    if pf and pf.get("rule") in (RULE_ID, *tp.PREVIOUS_RULE_IDS) and pf.get("sleeve") == tp.SLEEVE:
        seg = _segment_note(pf)
        return (f'<div class="tr-note">{seg}</div>' if seg else "") + portfolio_html(pf, context=True)
    return PENDING_HTML


def tab_html(ledger: dict | None, trades: list[dict], error: str | None = None) -> str:
    e = html.escape
    ledger = ledger or new_ledger()
    s = summary(trades)
    start = (ledger.get("portfolio") or {}).get("start") if not ledger.get("_pending") else None
    start = start or "新ルール開始待ち"
    days = sum(v.get("rule") == RULE_ID and d >= EFFECTIVE_DATE for d, v in ledger.get("sessions", {}).items())
    fmt = lambda v, f: "—" if v is None else f(v)
    grid = "".join(f"<div><i>{k}</i><b>{v}</b></div>" for k, v in (
        ("本命の数", str(s["signals"])), ("確定", str(s["closed"])), ("保有中", str(s["open"])),
        ("勝率（確定）", fmt(s["win"], lambda v: f"{v:.0%}")), ("平均（確定）", _p(s["avg"])),
        ("中央値（確定）", _p(s["median"])), ("買い増し込み平均", _p(s["avg_add"])),
        ("平均保有日数", fmt(s["days"], lambda v: f"{v:.0f}日")),
        (f"QQQとの差（{s['vs_qqq_n']}件）", _p(s["vs_qqq"])),
    ))
    order = sorted(trades, key=lambda t: (t["session"], t["ticker"]), reverse=True)
    rows = "".join(
        f'<tr><td><b data-tkone="{e(t["ticker"])}">{e(t["ticker"])}</b></td><td>{e(t["session"][5:].replace("-", "/"))}</td>'
        f'<td>{"$" + format(t["entry"], ",.2f") if t.get("entry") else "—"}</td>'
        f'<td>{"$" + format(t["last"], ",.2f") if t.get("last") else "—"}</td>'
        f'<td>{_p(t.get("ret"))}</td><td>{_p(t.get("ret_add"))}</td>'
        f'<td>{_p(t["ret"] - t["qqq"]) if "qqq" in t else "—"}</td>'
        f'<td>{t["days"] if t.get("days") else "—"}</td>'
        f'<td>{e(t["status"])}{"（データ途絶）" if t.get("stale") else ""}{"＊" if t.get("revised") else ""}</td></tr>'
        for t in order) or '<tr><td colspan="9" class="tr-none">まだ記録がありません。次の更新から記録します。</td></tr>'
    fails = [f for f in ledger.get("failures", []) if f.get("session") not in ledger.get("sessions", {})]
    warn = ""
    if error:
        warn += f'<div class="tr-warn">記録ファイルを読めなかったため、今回は記録も表示も更新していません（{e(error)}）。</div>'
    if fails:
        warn += (f'<div class="tr-warn">入力欠落で本命を記録できなかった日：'
                 f'{e("、".join(sorted({f["session"] for f in fails})))}（0件とは扱っていません）</div>')
    return (
        f'<section id="{TAB_ID}"><div class="card" id="track-record-card" data-rule="{RULE_ID}">'
        '<div class="chd"><h2>運用成績（ルールどおりの売買）<span class="h2en">Track Record</span></h2></div>'
        f'<div class="sub">毎日公開した本命を、Rulesタブの資金管理（最大{tp.MAX_NAMES}銘柄・初回は12/25まで{INITIAL_LABEL}、12/28の判定から{SIZE_LABEL}・+10%と+20%で値幅が縮んでいれば同額買い増し・'
        f'1銘柄40%まで・個別株は総資産の{STOCK_CAP_NOW_LABEL}まで（12/25までは{STOCK_CAP_LABEL}）・余剰資金はTQQQルール枠）で売買した場合のモデル記録。実口座ではありません。</div>'
        + warn + '<div class="tr-sec" style="border-top:0;padding-top:0;margin-top:10px">ルール運用の記録（公開後）</div>'
        + current_inventory_html(ledger) + reality_html() + backtest_html(ledger) + history_html(ledger)
        + '<details class="tr-more"><summary>本命1件ごとのシグナル成績</summary>'
        f'<div class="tr-grid">{grid}</div>'
        '<div class="tr-wrap"><table><tr><th>銘柄</th><th>本命の日</th><th>買値（翌始値）</th><th>現在/売値</th>'
        f'<th>損益</th><th>買い増し込み</th><th>QQQとの差</th><th>日数</th><th>状態</th></tr>{rows}</table></div>'
        '<div class="tr-note">資金や銘柄数の枠を考えず、本命を1件ずつ追った成績（銘柄選びそのものの強さを見る用）。</div></details>'
        '<div class="tr-note"><b>約定</b>：本命は引け後に公開するので<b>翌営業日の始値</b>で買う（Rulesタブ・成績タブの検証も同じく翌営業日の寄り）。'
        '枠が足りない日は189日リターンの高い順、保有中の銘柄は重ねて買わない。損切りは買値−8%（窓で下回ればその始値）。'
        '安値21EMA割れは引けで確定し<b>翌営業日の始値</b>で売り。買い増しは終値が買値+10%・+20%に届いた翌営業日の始値で最初と同じ金額（12月28日の終値からは、その日の値幅が10日÷50日で0.9以下の時だけ）、'
        f'ただし1銘柄が資金の40%を超えない範囲。{EFFECTIVE_DATE}の公開分からは、新規・買い増しで個別株の合計が総資産の{STOCK_CAP_LABEL}を超えない範囲（売って減らしはしない）。12月28日の公開分からは{STOCK_CAP_NOW_LABEL}まで。'
        f'{tp.GUARD_DATE}の売買からは、<b>利益保護</b>（終値が買ってからの最高値の−15%を下回ったら翌営業日の始値で売り）と'
        f'<b>守りモード</b>（前日の引けで成立なら新規停止・始値で個別株を総資産の{tp.GUARD_STOCK:.0%}まで比例で売る）も執行する（守りモードは{tp.GUARD_OFF_FROM}の公開分から廃止）。<br/>'
        f'<b>余剰資金</b>：毎朝、現金とTQQQルール枠の合計を、前日に公開した比率（Rulesタブ7：10月30日の公開分からは好調{SLEEVE_NORMAL}%・不調と大底フル中は{SLEEVE_WEAK}%、12月28日の公開分からは不調でもQQQが52週高値から3%以内の日は{SLEEVE_NEAR_HIGH}%。それまでは通常50〜60%、不調でQQQが200日線より上の日は100%）でTQQQルール枠に置く。'
        '枠の中身はRulesタブ9のTQQQ目標を終値で判定し翌営業日の始値で執行し、TQQQ以外は現金（10月16日判定分までは金か短期国債）。現金は金利0%。'
        '実際の売買では、目標の比率が同じ間は総資産の10%以上ずれた時だけTQQQを直す（12月30日の判定から）。ここのモデルは毎日合わせる計算のまま。'
        '比較用の「QQQ（同期間）」はQQQの持ちっぱなし。地合い停止の日は新規で買わない。<br/>'
        '<b>記録のしかた</b>：本命はその日の最初の公開内容で確定し、売買の結果とともに '
        '<code>track-record/signals.json</code> に保存（Gitの履歴と毎日のスナップショットに残る）。'
        'あとで再計算して本命が変わった日は＊印（成績は最初の公開内容で計算）。手数料・スリッページ・税金・テーマ枠は含みません。<br/>'
        '過去の成績は将来の成績を保証しません。売買の推奨ではなく、ルールの検証記録です。</div>'
        '</div></section>'
    )


def _n(v: float) -> str:
    return f"{v:.1f}%".replace("-", "−")


def _sn(v: float) -> str:
    """Signed percent (+2.7% / −8.1%)."""
    return f"{v:+.1f}%".replace("-", "−")


def month_to_date(ledger: dict | None) -> tuple[str, float, str] | None:
    """(YYYY-MM, return so far this month, base label) of the rule-run model, from its marks."""
    pf = (ledger or {}).get("modeled_portfolio") or (ledger or {}).get("current_portfolio")
    eq = [e for e in (pf or {}).get("equity", []) if e[1]]
    if len(eq) < 2:
        return None
    month = str(eq[-1][0])[:7]
    before = [e for e in eq if str(e[0])[:7] < month]
    if before:
        base, label = float(before[-1][1]), "前月末から"
    else:
        first = [e for e in eq if str(e[0])[:7] == month][0]
        base, label = float(first[1]), f'記録開始の{str(first[0])[5:].replace("-", "/")}から'
    return month, float(eq[-1][1]) / base - 1, label


def _monthly_returns(col: int) -> list[tuple[str, float]]:
    """Complete-month returns of one CURVE column (the last, partial month is left out)."""
    import backtest_summary as bt
    pts = bt.CURVE[:-1]
    return [(pts[i][0], pts[i][col] / pts[i - 1][col] - 1) for i in range(1, len(pts))]


def distribution_html(mtd: tuple[str, float, str] | None = None) -> str:
    """Monthly-return histogram of the current rule (backtest) with this month's model return marked."""
    import statistics as stx
    rets = _monthly_returns(1)
    rs = [r for _, r in rets]
    n = len(rs)
    mean, med = sum(rs) / n, stx.median(rs)
    geo = math.prod(1 + r for r in rs) ** (1 / n) - 1
    sd = stx.pstdev(rs)
    w = 0.05
    cur = mtd[1] if mtd else None
    lo_b = math.floor(min(rs + ([cur] if cur is not None else [])) / w)
    hi_b = math.floor(max(rs + ([cur] if cur is not None else [])) / w)
    bins = [[b * w, (b + 1) * w, []] for b in range(lo_b, hi_b + 1)]
    for k, r in rets:
        bins[math.floor(r / w) - lo_b][2].append(k)
    W, H, L, R, T, B = 680, 260, 26, 8, 44, 34
    mx = max(len(b[2]) for b in bins) or 1
    bw = (W - L - R) / len(bins)
    y = lambda c: T + (H - T - B) * (1 - c / (mx * 1.1))
    bars = ""
    for i, (a, b_, ms) in enumerate(bins):
        x = L + i * bw
        col = "#18813d" if a >= 0 else "#c62828"
        tip = f'{a * 100:+.0f}〜{b_ * 100:+.0f}%：{len(ms)}か月' + (f'（{"、".join(m.replace("-", "/") for m in ms[-6:])}）' if ms else "")
        bars += (f'<rect x="{x + 1:.1f}" y="{y(len(ms)):.1f}" width="{max(bw - 2, 1):.1f}" height="{y(0) - y(len(ms)):.1f}" '
                 f'fill="{col}" opacity="0.75"><title>{e_(tip)}</title></rect>')
        if ms:
            bars += f'<text x="{x + bw / 2:.1f}" y="{y(len(ms)) - 4:.1f}" font-size="17" fill="#565243" text-anchor="middle">{len(ms)}</text>'
        if i % 3 == 0:
            bars += f'<text x="{x:.1f}" y="{H - 8}" font-size="18" fill="#8a877c" text-anchor="middle">{a * 100:+.0f}%</text>'
    zero_x = L + (-lo_b) * bw
    bars += f'<line x1="{zero_x:.1f}" x2="{zero_x:.1f}" y1="{T}" y2="{H - B}" stroke="#aaa591" stroke-dasharray="3 3"/>'
    mark = ""
    if cur is not None:
        i = math.floor(cur / w) - lo_b
        cx = L + i * bw + bw / 2
        cnt = len(bins[i][2])
        mark = (f'<path d="M{cx:.1f} {y(cnt) - 22:.1f} l-9 -13 h18 z" fill="#1b1a18"/>'
                f'<text x="{cx:.1f}" y="{y(cnt) - 40:.1f}" font-size="19" font-weight="700" fill="#1b1a18" text-anchor="middle">今月</text>')
    svg = (f'<svg class="tr-bt" viewBox="0 0 {W} {H}" role="img" aria-label="月ごとの騰落率の分布">{bars}{mark}</svg>')
    worst = sorted(rets, key=lambda kr: kr[1])[:5]
    best = sorted(rets, key=lambda kr: -kr[1])[:5]
    lst = lambda xs: "、".join(f'{k.replace("-", "/")} {r * 100:+.1f}%'.replace("-", "−") for k, r in xs)

    def row(name, col):
        rr = [r for _, r in _monthly_returns(col)]
        g = math.prod(1 + r for r in rr) ** (1 / len(rr)) - 1
        return (f'<tr><td>{e_(name)}</td><td>{_n(stx.median(rr) * 100)}</td><td>{_n(((1 + g) ** 12 - 1) * 100)}</td>'
                f'<td>{_n(min(rr) * 100)}</td><td>{sum(r < 0 for r in rr) / len(rr):.0%}</td></tr>')
    now = ""
    if mtd:
        k, r, label = mtd
        below = sum(x < r for x in rs) / n
        now = (f'<div class="tr-note"><b>今月（{k.replace("-", "/")}・{e_(label)}）はルール運用モデルで{_n(r * 100)}</b>。'
               f'過去{n}か月のうち{below:.0%}がこれより下（▼の棒）。</div>')
    return (
        '<div class="tr-sec">月ごとの騰落率の分布（現行・過去検証）</div>'
        f'<div class="tr-note" style="margin-top:2px">{n}か月（{rets[0][0].replace("-", "/")}〜{rets[-1][0].replace("-", "/")}）・5%刻み。'
        f'平均{_n(mean * 100)}・中央値{_n(med * 100)}・幾何平均{_n(geo * 100)}（年率{_n(((1 + geo) ** 12 - 1) * 100)}）・'
        f'標準偏差{sd * 100:.1f}%・マイナスの月{sum(r < 0 for r in rs) / n:.0%}。棒に触れると月が出る。</div>'
        + now + svg
        + '<div class="tr-wrap tr-alt"><table><tr><th>月次</th><th>中央値</th><th>年率換算</th><th>最悪月</th><th>マイナス月</th></tr>'
        + row("現行", 1) + row("QQQ", 4) + row("TQQQ", 5) + '</table></div>'
        '<div class="tr-note" style="margin-top:0">QQQ・TQQQは持ちっぱなし。</div>'
        f'<div class="tr-note">最悪の5か月：{lst(worst)}<br/>最良の5か月：{lst(best)}</div>'
    )


def holding_html() -> str:
    """Multiple after N years, starting at any month-end: worst / median / best."""
    import backtest_summary as bt
    import statistics as stx
    pts = bt.CURVE[:-1]

    def cell(col, years):
        k = 12 * years
        xs = [pts[i + k][col] / pts[i][col] for i in range(len(pts) - k)]
        if not xs:
            return "—"
        return (f'<b>{stx.median(xs):.2f}倍</b><br/><span class="tr-sub">最悪{min(xs):.2f}<br/>最良{max(xs):.2f}</span>')
    rows = "".join(f'<tr><td>{y}年</td><td>{cell(1, y)}</td><td>{cell(4, y)}</td><td>{cell(5, y)}</td></tr>' for y in (1, 2, 3, 5))
    return ('<div class="tr-sec">何年持つと何倍か（どの月末に始めても）</div>'
            '<div class="tr-wrap tr-alt"><table><tr><th>保有</th><th>現行</th><th>QQQ</th><th>TQQQ</th></tr>'
            f'{rows}</table></div><div class="tr-note" style="margin-top:0">太字＝中央値、下に最悪と最良。QQQ・TQQQは持ちっぱなし。</div>'
            '<div class="tr-note">過去検証の月末資産から、始める月をずらして数えた倍率。1年だと最悪で資産が減る時期もあるが、'
            '現行は2年以上持てば過去はどの月に始めてもプラスだった（将来も同じとは限らない）。</div>')


def reality_html() -> str:
    """How much to put in, what is left after tax, in yen, and how deep it can fall (2026-12-31 study)."""
    import backtest_summary as bt
    near = lambda v: "ほぼ0%" if v == 0 else f"{v}%"  # noqa: E731
    share = "".join(f'<tr{" class=" + chr(34) + "cur" + chr(34) if s in (70, 80) else ""}><td>{s}%</td><td>{_n(c)}</td><td>{_n(d)}</td>'
                    f'<td>{near(o)}</td></tr>' for s, c, d, o in bt.SHARE)
    real = "".join(f'<tr><td>{e_(k)}</td><td>{_n(c)}</td><td>{_n(d) if d is not None else "—"}</td></tr>' for k, c, d in bt.REALITY)
    odds = "".join(f'<tr><td>{y}</td>' + "".join(f"<td>{near(v)}</td>" for v in vs) + "</tr>" for y, *vs in bt.ODDS)
    return (
        '<div id="track-reality"><div class="tr-sec">いくら入れるか・手元に残る額</div>'
        f'<div class="tr-note" style="margin-top:2px">総資産のうちルールに入れる割合ごとの過去の結果（残りは現金、{bt.REALITY_PERIOD}）。'
        '下の「過去検証」とは別の計算なので、この枠の中だけで比べる。</div>'
        '<div class="tr-wrap tr-alt"><table><tr><th>入れる割合</th><th>年率</th><th>最大DD</th><th>3年以内に−30%以下</th></tr>'
        f'{share}</table></div>'
        '<div class="tr-note"><b>許容が−30%くらいなら70〜80%が目安。</b>割合を変えても売買ルールは同じ。</div>'
        '<details class="tr-more"><summary>税引き後・円ベース・下落の確率</summary>'
        f'<div class="tr-wrap tr-alt"><table><tr><th>見方</th><th>年率</th><th>最大DD</th></tr>{real}</table></div>'
        '<div class="tr-note">税は毎年末の利益に20.315%、損失は3年繰り越し。円ベースは10年で2割の円高なら年率約67%、3割なら約65%。'
        '2015年以降の数字は、その時期に合わせて作ったルールの成績なので、これからは低く見ておく。</div>'
        '<div class="tr-wrap tr-alt"><table><tr><th>全額なら</th><th>−20%以下</th><th>−30%以下</th><th>−40%以下</th><th>元本割れ</th></tr>'
        f'{odds}</table></div>'
        '<div class="tr-note">期間中に一度でもそこまで下がる確率と、期間の終わりに元本を割っている確率。過去の値動きを63営業日ずつ並べ替えた5,000通り（設定と銘柄を少しずらした版、2015年以降）。'
        '2001〜14年の値動きだけで同じ計算をすると、3年後の元本割れは20%、10年以内の−40%以下は42%。</div></details></div>'
    )


def backtest_html(ledger: dict | None = None) -> str:
    """Realistic backtest (next-open fills) of the current rule and its alternatives."""
    import backtest_summary as bt
    import math
    cur = bt.CURRENT
    cur_cls = ' class="cur"'
    totals = "".join(f'<tr{cur_cls if "現行" in k else ""}><td>{e_(k)}</td><td>{_n(c)}</td><td>{_n(d)}</td><td>{m}倍</td></tr>'
                     for k, c, d, m in bt.TOTALS)
    # log-scale chart of month-end equity
    W, H, L, R, T, B = 680, 250, 34, 8, 10, 22
    pts = bt.CURVE
    vmax = max(max(r[1:]) for r in pts)
    ly = lambda v: T + (H - T - B) * (1 - math.log10(v) / math.log10(vmax))
    lx = lambda i: L + (W - L - R) * i / (len(pts) - 1)
    series = [(1, "#18813d", "TQQQ枠（現行）", 2.4), (2, "#3774d3", "QQQ枠", 1.6), (3, "#9a978c", "個別株だけ", 1.6),
              (4, "#c9c5b9", "QQQ（持ちっぱなし）", 1.4)]
    grid = "".join(f'<line x1="{L}" x2="{W - R}" y1="{ly(g):.1f}" y2="{ly(g):.1f}" stroke="#e6e3dc"/>'
                   f'<text x="{L - 4}" y="{ly(g) + 4:.1f}" font-size="11" fill="#8a877c" text-anchor="end">{g:g}</text>'
                   for g in (1, 10, 100) if g <= vmax)
    years = "".join(f'<text x="{lx(i):.1f}" y="{H - 6}" font-size="11" fill="#8a877c" text-anchor="middle">{d[2:4]}</text>'
                    for i, (d, *_) in enumerate(pts) if d.endswith("-12") and int(d[:4]) % 2 == 0)
    lines = "".join(f'<polyline fill="none" stroke="{c}" stroke-width="{w}" points="'
                    + " ".join(f"{lx(i):.1f},{ly(r[k]):.1f}" for i, r in enumerate(pts)) + '"/>'
                    for k, c, _, w in reversed(series))
    legend = "".join(f'<span style="color:{c}">━ {e_(n)}</span>' for _, c, n, _ in series)
    chart = (f'<svg class="tr-bt" viewBox="0 0 {W} {H}" role="img" aria-label="過去検証の資産推移（対数目盛）">'
             f'{grid}{years}{lines}</svg><div class="tr-legend">{legend}<span class="tr-range">月末の資産（開始=1・対数目盛）</span></div>')
    alt_rows, last = "", None
    for g, k, c, d, h1, h2 in bt.ALTERNATIVES:
        if g != last and g != "現行":
            alt_rows += f'<tr class="grp"><td colspan="5">{e_(g)}</td></tr>'
        last = g
        alt_rows += (f'<tr{cur_cls if g == "現行" else ""}><td>{e_(k)}</td><td>{_n(c)}</td><td>{_n(d)}</td>'
                     f'<td>{_n(h1)}</td><td>{_n(h2)}</td></tr>')
    why = [
        f"<b>10/29の見直し</b>：条件を少しずらしても崩れにくい形に（TQQQルールは切替型だけ・大底フル30日・HY上限×1.075、通常の枠60%→{SLEEVE_NORMAL}%、守りモード廃止）。"
        f"1つずつ戻すとどれも年率が下がるか横ばい。全部戻した10/18の設定は同じ計算で{_n(bt.ALT['10/18の設定（全部戻す）'][0])}・{_n(bt.ALT['10/18の設定（全部戻す）'][1])}",
        f"<b>10/30の見直し</b>：ブレイク成功度の使い方を、好調{SLEEVE_NORMAL}%（現金）・不調{SLEEVE_WEAK}%（200日線の条件なし）に。10/29の設定（好調50%）は同じ計算で{_n(bt.ALT['10/29の設定に戻す'][0])}・{_n(bt.ALT['10/29の設定に戻す'][1])}。"
        "個別株が伸びている時期にTQQQを重ねても上積みは小さく、下げを深くするだけだった",
        f"<b>12/28の見直し</b>：不調でもQQQが52週高値から3%以内の日は枠を{SLEEVE_NEAR_HIGH}%に下げ、株の上限を{STOCK_CAP_LABEL}から{STOCK_CAP_NOW_LABEL}へ。"
        "手元の計算で年率76.0%→76.2%とほぼ同じまま、最大DDは−39.5%→−35.4%、高値から−20%より深い日は519日→164日（Rulesタブ7）",
        f"<b>株の上限と枠（10/13）</b>：個別株を総資産の{STOCK_CAP_LABEL}までにして、余った分を枠60%でTQQQルールに回すと、上限なし・枠50%より年率が上がり（10/13時点の計算で{_n(bt.ALT['株の上限なし・枠50%/100%（10月12日までの設定）'][0])}→{_n(bt.V6['cagr'])}）、前半・後半とも上、最大DDも少し浅い。"
        "株が満杯の日に新しい本命を買えない代わりに、指数側（TQQQルール）の比重が上がる。ただし最悪の年（2022年）は−12.3%→−15.4%と深くなる",
        "<b>12/28の見直し（買い増し）</b>：足すのは、届いた日の値幅が縮んでいる時（0.9以下）だけに。設定を400通りにずらした税引き後の計算で年率39.6%→40.1%とほぼ同じまま、"
        "買い増しした売買は73件→48件、−2R以下の負けは3.1%→0.4%（Rulesタブ4）。下の過去検証の数字は、この条件を入れる前のもの",
        "<b>1銘柄の大きさ</b>：2026年12月28日の判定から、QQQが52週高値から2%以内の日は1/12、それ以外は20%（個別株だけの検証で年率22.5%→25.5%・最大DD−27.0%→−23.8%、Rulesタブ4）。10月の計算では、一律の5銘柄×20%は「本命の日の終値で買える」前提でだけ上で、実際に買える翌日の寄りでは下回った。8銘柄・10銘柄は下がる",
        f"<b>余剰資金の置き先</b>：TQQQルール枠が年率でQQQより約{round(cur['cagr'] - cur['qqq_cagr'])}pt上",
        f"<b>枠外の現金</b>：DDを浅くする役。枠を増やすほど年率は上がるがDDも深くなる（現金なしで{_n(bt.ALT['株は80%まで・枠100%（枠外の現金なし）'][1])}）。"
        f"許容DD−30%に近づけたいなら「株は70%まで・枠50%」（年率{_n(bt.ALT['株は70%まで・枠50%/100%（DDを−30%に近づける）'][0])}・最大DD{_n(bt.ALT['株は70%まで・枠50%/100%（DDを−30%に近づける）'][1])}）",
        "<b>TQQQルールの中身</b>：2026-10-29に、条件をずらすと効果が消える部品（投げ売り反発・①早期再エントリー・改良案）を外した。"
        "HY上限は2000〜09年や2018〜26年の下げで最大DDを浅くする保険として残す（詳細はRulesタブ9）",
    ]
    return (
        f'<div class="tr-sec">過去検証（{bt.PERIOD}・翌営業日の寄りで売買）</div>'
        f'<div class="tr-note" style="margin-top:2px">サイトの記録と同じ計算（本命は翌営業日の寄りで買い、21EMA割れ・買い増しも翌寄り）に、'
        '過去の本命を流した結果。現存銘柄のみ・手数料と税金なし。</div>'
        '<div class="tr-wrap tr-alt"><table><tr><th>余剰資金の置き先</th><th>年率</th><th>最大DD</th><th>倍率</th></tr>'
        f'{totals}</table></div>{chart}'
        f'<div class="tr-note">現行は2015〜20年が年率{_n(cur["h1"])}、2021〜26年が{_n(cur["h2"])}。負けた年は2022年（{_n(cur["worst_year"][1])}）。'
        f'最大DDは{_n(cur["dd"])}（下の訂正のとおり、実際は−40%前後を見込む）。年内DDは平均{_n(cur["dd_mean"])}・中央値{_n(cur["dd_median"])}。年ごとの数字はRulesタブ「成績（単年）」。</div>'
        + f'<div class="tr-note">{bt.RECHECK_NOTE}</div>'
        + distribution_html(month_to_date(ledger)) + holding_html()
        + '<div class="tr-note">現行＝v6の株の上限＋枠（好調0%・不調100%）・見直し後のTQQQルール（大底フル30日）・利益保護・成功度の戻り線（10/30に手元で再計算、守りモードなし）。下の設定比較の「10/13時点」は旧計算で、基準はv6の年率55.0%。</div>'
        '<div class="tr-sec">設定の比較（なぜ今の設定か）</div>'
        '<div class="tr-wrap tr-alt"><table><tr><th>設定</th><th>年率</th><th>最大DD</th><th>15〜20年</th><th>21〜26年</th></tr>'
        f'{alt_rows}</table></div>'
        '<ul class="tr-why">' + "".join(f"<li>{x}</li>" for x in why) + '</ul>'
    )


def trades_for_display(ledger: dict) -> list[dict]:
    out = []
    for session, entry in ledger.get("sessions", {}).items():
        for row in entry.get("best", []):
            state = ledger.get("trades", {}).get(f"{session}:{row['t']}") or {
                "ticker": row["t"], "session": session, "status": "約定待ち"}
            m = metrics(state)
            m["revised"] = int(entry.get("revisions", 0)) > 0
            out.append(m)
    return out


def apply(text: str, ledger: dict | None, trades: list[dict], error: str | None = None) -> str:
    if f'id="{TAB_ID}"' in text:
        text = re.sub(rf'<section id="{TAB_ID}">.*?</section>', '', text, count=1, flags=re.S)
    anchor = '<section id="t-alloc">'
    end = text.find("</section>", text.find(anchor)) if anchor in text else -1
    if end < 0:
        return text
    end += len("</section>")
    text = text[:end] + tab_html(ledger, trades, error) + text[end:]
    if f'<a class="tabx" href="#{TAB_ID}"' not in text:
        link = (f'<a class="tabx" href="#{TAB_ID}" onclick="tab(\'{TAB_ID}\',this);return false;">{TAB_LABEL}</a>')
        m = re.search(r'<a class="tabx"[^>]*href="#t-alloc"[^>]*>.*?</a>', text)
        if m:
            text = text[:m.end()] + link + text[m.end():]
    text = re.sub(r'<style id="track-record-style">.*?</style>', '', text, count=1, flags=re.S)
    text = text.replace("</head>", STYLE + "</head>", 1)
    import fold
    return fold.ensure(apply_rules(text, ledger, error))


RULES_BLOCK_ID = "rules-live-record"
RULES_ANCHOR = '<div class="rh">成績（単年）</div>'


def monthly(equity: list) -> list[tuple[str, float | None, float | None]]:
    """(YYYY-MM, rule return, QQQ return) per calendar month, from month-end marks."""
    pts = [(d, v, q) for d, v, q in equity if v is not None]
    if len(pts) < 2:
        return []
    ends: dict[str, tuple[float, float | None]] = {}
    for d, v, q in pts[1:]:
        ends[d[:7]] = (v, q)
    out, prev_v, prev_q = [], pts[0][1], pts[0][2]
    for month, (v, q) in ends.items():
        out.append((month, v / prev_v - 1, (q / prev_q - 1) if q and prev_q else None))
        prev_v, prev_q = v, q
    return out


def rules_block(ledger: dict | None, error: str | None = None) -> str:
    link = ('<a href="#t-record" onclick="var a=document.querySelector(\'nav a[href=&quot;#t-record&quot;]\');'
            'if(a){a.click();return false;}">成績タブ</a>')
    head = f'<div id="{RULES_BLOCK_ID}"><div class="rh">ルール運用の記録（公開後）</div>'
    if error or ledger is None:
        return head + f'<div class="rnote">記録ファイルを読めなかったため表示していません。詳細は{link}。</div></div>'
    pf = ledger.get("modeled_portfolio") or ledger.get("portfolio")
    if ledger.get("modeled_portfolio"):
        head = (f'<div id="{RULES_BLOCK_ID}"><div class="rh">ルール運用の記録（公開後）</div><div class="rnote">'
                f'{e_(pf["reconstruction"]["as_of"])}までは公開済みの本命に当時のルールを当てはめた再計算、以後は毎日の記録。'
                f'{_segment_note(pf)}実口座ではありません。</div>')
    elif pf and _segment_note(pf):
        head += f'<div class="rnote">{_segment_note(pf)}</div>'
    if ledger.get("_pending") and not ledger.get("modeled_portfolio"):
        note = PENDING_HTML.replace('<div class="tr-empty">', "").replace("</div>", "")
        return head + f'<div class="rnote">{note}詳細は{link}。</div></div>'
    if not pf or len(pf.get("equity", [])) < 2:
        start = ((pf or {}).get("start") or "次の更新")
        return (head + f'<div class="rnote">毎日公開した本命を、このルールどおりに売買した場合の実績を記録しています。'
                f'{html.escape(start)}の本命を翌営業日の始値で買うところから集計が始まります。詳細は{link}。</div></div>')
    st = tp.stats(pf)
    eq = pf["equity"]
    rel = _p(st["ret"] - st["qqq"]) if "qqq" in st else "—"
    pairs = [("期間", f"{html.escape(eq[0][0])} 〜 {html.escape(eq[-1][0])}"), ("ルール運用", _p(st.get("ret"))),
             ("QQQ（同期間）", _p(st.get("qqq"))), ("QQQとの差", rel), ("最大DD", _p(st.get("dd"))),
             ("確定した売買", f'{st["closed"]}件' + (f'（勝率{st["win"]:.0%}）' if st.get("win") is not None else ""))]
    summary = ('<table class="rtb">' + "".join(f'<tr><td>{k}</td><td class="n">{v}</td></tr>' for k, v in pairs)
               + '</table>')
    months = monthly(eq)[-12:]
    mtable = ""
    if months:
        mrows = "".join(f'<tr><td>{m[:4]}/{m[5:]}</td><td class="n">{_p(a)}</td><td class="n">{_p(b)}</td>'
                        f'<td class="n">{_p(a - b) if b is not None else "—"}</td></tr>' for m, a, b in reversed(months))
        mtable = ('<table class="rtb"><tr><th>月</th><th>ルール運用</th><th>QQQ</th><th>差</th></tr>' + mrows + '</table>')
    return (head + summary + mtable
            + f'<div class="rnote">毎日公開した本命を、このルールどおり（最大{MAX_NAMES}銘柄・初回は12/25まで{INITIAL_LABEL}、12/28の判定から{SIZE_LABEL}・+10%と+20%で値幅が縮んでいれば同額買い増し・40%上限・'
            f'個別株は総資産の{STOCK_CAP_NOW_LABEL}まで（12/25までは{STOCK_CAP_LABEL}）・余剰資金はTQQQルール枠）に売買した場合。約定は翌営業日の始値、手数料・税金なし。下の「成績（単年）」は過去データでの検証。詳細は{link}。</div></div>')


def apply_rules(text: str, ledger: dict | None, error: str | None = None) -> str:
    """Put the forward record into the Rules tab, just above the backtest's yearly table."""
    m = re.search(rf'<div id="{RULES_BLOCK_ID}">', text)
    if m:                                   # balanced removal of the previous block
        depth = 0
        for tag in re.finditer(r"<(/?)div\b[^>]*>", text[m.start():]):
            depth += -1 if tag.group(1) else 1
            if depth == 0:
                text = text[:m.start()] + text[m.start() + tag.end():]
                break
    start = text.find('id="rules-card"')
    i = text.find(RULES_ANCHOR, start) if start >= 0 else -1
    if i < 0 and start >= 0:
        i = text.find('<div class="rh">成績（単年）</div>', start)
    if i < 0:
        return text
    return text[:i] + rules_block(ledger, error) + text[i:]


def run(text: str, frame: pd.DataFrame, session: str, root: Path, qqq_path: Path | None = None) -> str:
    """Daily refresh: freeze today's 本命, advance every open trade, save, render."""
    path = root / LEDGER
    try:
        ledger = load(path)
    except LedgerError as exc:
        print(f"track record ledger not updated: {exc}", flush=True)
        return apply(text, None, [], error=str(exc))
    last = frame[frame["date"] == pd.Timestamp(session)].set_index("ticker")["close"].to_dict()
    _, best = published_best(text)
    r189 = returns_189(frame[frame["ticker"].isin(best)], session) if best else {}
    record(ledger, text, session, {k: float(v) for k, v in last.items()}, r189=r189)
    qqq = qqq_bars(qqq_path or root / "data" / "market_inputs.json")
    advance_all(ledger, frame, qqq)
    fund = tqqq_rule.fund_bars(tqqq_rule.load(root / tqqq_rule.LEDGER))
    if ledger.get("modeled_portfolio"):
        # The pinned five-name reconstruction is now the ONE current series.
        # Original saved portfolios remain immutable history, not a second tracker.
        ledger["modeled_portfolio"] = tp.advance(ledger["modeled_portfolio"], ledger["sessions"],
                                                frame, qqq, session, fund=fund)
    else:
        pf = prepare_portfolio(ledger)
        if pf:
            ledger["portfolio"] = tp.advance(pf, ledger["sessions"], frame, qqq, session, fund=fund)
    save(ledger, path)
    return apply(text, display_ledger(ledger, root), trades_for_display(ledger))


def _saved_frame(root: Path, session: str | None) -> pd.DataFrame | None:
    """The last refresh's OHLCV (Actions cache work/ohlcv.csv), up to its session."""
    path = root / "work" / "ohlcv.csv"
    if not session or not path.is_file():
        return None
    f = pd.read_csv(path, usecols=["ticker", "date", "open", "high", "low", "close", "volume"])
    f["ticker"] = f["ticker"].astype(str).str.upper()
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    for c in ("open", "high", "low", "close", "volume"):
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f[f["date"].notna() & (f["date"] <= pd.Timestamp(session))]
    return f if not f.empty and f["date"].max() == pd.Timestamp(session) else None


def display_ledger(ledger: dict, root: Path) -> dict:
    """Render saved results only (no rebuilding on display)."""
    pf = ledger.get("portfolio")
    pending = not ledger.get("modeled_portfolio") and (not pf or pf.get("rule") not in (RULE_ID, *tp.PREVIOUS_RULE_IDS)
                                                       or pf.get("sleeve") != tp.SLEEVE)
    return {**ledger, "_pending": pending}


def render_only(text: str, root: Path) -> str:
    """Display workflows: render the committed ledger; never record or advance."""
    try:
        ledger = load(root / LEDGER)
    except LedgerError as exc:
        return apply(text, None, [], error=str(exc))
    return apply(text, display_ledger(ledger, root), trades_for_display(ledger))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--html", default="source-mc57.html")
    a = ap.parse_args()
    root = Path(a.root)
    page = root / a.html
    page.write_text(render_only(page.read_text(encoding="utf-8"), root), encoding="utf-8")
