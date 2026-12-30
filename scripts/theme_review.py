"""横断テーマ monthly review: swaps theme members automatically (display only, never the swing rules).

Runs in the first refresh of each month (cross_themes.run).  The hand-picked list in seed/cross-themes.json stays the
yardstick; this only keeps an overlay next to it, seed/cross-themes-auto.json:
  auto   : stocks added.   Needs all of: residual correlation with the theme >= max(0.50, theme median - 0.10) now and
           within 0.05 of that 21 sessions ago; business description matches the theme's words at least twice; liquid.
           At most 2 per theme and review and 40% of the picked list.  Leaves when the correlation falls under 0.30.
  paused : picked stocks that stopped moving with the theme: under 0.10 over both 60 and 120 days, now and 21 sessions
           ago.  Back when either window is 0.30 or more.  A theme never goes under 5 picked members, and themes that do
           not move together themselves (median < 0.30) are left alone.
Correlation: 120-day returns after removing the market and technology averages, against the mean of the PICKED members
(itself left out), so added names never pull the theme towards themselves.

Local walk-forward check (32 monthly reviews to 2026-12, today's lists and descriptions, so somewhat flattering):
88% of the added names still moved with the theme over the next 60 days (picked members 77%, price-only rule 81%);
28% of the paused ones came back within 60 days.  It checks "moves together", not returns.
Without descriptions (Yahoo down) nothing is changed and the next refresh tries again.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

AUTO = "seed/cross-themes-auto.json"
LONG, SHORT, BACK = 120, 60, 21
ADD, GAP, CONFIRM, LEAVE = .50, .10, .05, .30
PAUSE, RETURN, MIN_COH = .10, .30, .30
HITS, PER_REVIEW, SHARE, FLOOR = 2, 2, .40, 5
MIN_PRICE, MIN_DV, CACHE_DAYS, KEEP_LOG = 5.0, 20e6, 180, 12


def effective(themes: list[dict], auto: dict | None) -> list[dict]:
    """The picked lists with the overlay applied."""
    a, p = ((auto or {}).get(k) or {} for k in ("auto", "paused"))
    out = []
    for x in themes:
        off, on = p.get(x["name"]) or {}, a.get(x["name"]) or {}
        keep = [t for t in x["members"] if t not in off]
        out.append({**x, "members": keep + [t for t in on if t not in x["members"]]})
    return out


def residuals(c: pd.DataFrame, v: pd.DataFrame, end: int, window: int, names: set[str], tech: set[str]) -> pd.DataFrame:
    """Daily returns of liquid stocks and ``names`` without the market and technology averages; ``end`` is exclusive."""
    c, v = c.iloc[:end], v.iloc[:end]
    dv = (c * v).tail(50).mean()
    liquid = [t for t in c.columns if dv[t] >= MIN_DV and c[t].iloc[-1] >= MIN_PRICE]
    r = c.pct_change(fill_method=None).clip(-.3, .3).tail(window)
    lt = [t for t in liquid if t in tech]
    x = np.c_[np.ones(len(r)), r[liquid].mean(axis=1), r[lt].mean(axis=1) if lt else np.zeros(len(r))]
    out = {}
    for t in sorted(set(liquid) | (names & set(c.columns))):
        y = r[t].to_numpy(float)
        k = ~np.isnan(y) & ~np.isnan(x).any(axis=1)
        if k.sum() < max(30, window // 2):
            continue
        e = np.full(len(y), np.nan)
        e[k] = y[k] - x[k] @ np.linalg.lstsq(x[k], y[k], rcond=None)[0]
        out[t] = e
    res = pd.DataFrame(out, index=r.index)
    res.attrs["liquid"] = set(liquid)
    return res


def scores(res: pd.DataFrame, picked: list[str]) -> pd.Series | None:
    """Correlation of every stock with the mean of the picked members (itself left out)."""
    core = [t for t in picked if t in res]
    if len(core) < 3:
        return None
    z = res / res.std()
    out = z.corrwith(z[core].mean(axis=1).where(z[core].notna().sum(axis=1) >= 3))
    for t in core:
        out[t] = z[t].corr(z[[u for u in core if u != t]].mean(axis=1))
    return out


def fetch_profiles(tickers: list[str]) -> dict[str, str]:
    """Business descriptions; raises when Yahoo keeps refusing, so the review waits for the next refresh."""
    import yfinance as yf
    out, bad = {}, 0
    for t in tickers:
        try:
            out[t] = yf.Ticker(t.replace(".", "-")).info.get("longBusinessSummary") or ""
            bad = 0
        except Exception as exc:
            bad += 1
            if bad >= 4:
                raise RuntimeError(f"business descriptions unavailable: {exc!r}") from exc
            time.sleep(5)
    if tickers and sum(bool(s) for s in out.values()) < len(tickers) / 2:
        raise RuntimeError("business descriptions missing for most candidates")
    return out


def _hits(text: str, themes: list[dict]) -> dict[str, int]:
    n = {x["name"]: len(re.findall(x["match"], text, re.I)) for x in themes if x.get("match")}
    return {k: v for k, v in n.items() if v}


def review(frame: pd.DataFrame, session: str, themes: list[dict], major: dict[str, str], prev: dict | None,
           profiles=fetch_profiles) -> dict | None:
    """The new overlay, or None when the history is too short.  Causal: uses data up to ``session`` only."""
    from cross_themes import TECH
    prev = prev or {}
    c, v = (frame.pivot_table(index="date", columns="ticker", values=k, aggfunc="last").sort_index() for k in ("close", "volume"))
    if len(c) < LONG + BACK + 1:
        return None
    n, names = len(c), {t for x in themes for t in x["members"]}
    names |= {t for d in (prev.get("auto") or {}).values() for t in d}
    tech = {t for t, m in major.items() if str(m).startswith(TECH)}
    res = {(w, b): residuals(c, v, n - b, w, names, tech) for w in (LONG, SHORT) for b in (0, BACK)}
    liquid = res[LONG, 0].attrs["liquid"]
    auto = {k: dict(d) for k, d in (prev.get("auto") or {}).items()}
    paused = {k: dict(d) for k, d in (prev.get("paused") or {}).items()}
    log, wanted = [], {}
    for x in themes:
        th, picked = x["name"], x["members"]
        s = {k: scores(r, picked) for k, r in res.items()}
        now, ago = s[LONG, 0], s[LONG, BACK]
        if now is None:
            continue
        def g(key, t):
            return float(s[key].get(t, np.nan)) if s[key] is not None else np.nan
        on, off = auto.setdefault(th, {}), paused.setdefault(th, {})
        for t in list(on):
            if t in picked or not g((LONG, 0), t) >= LEAVE:
                del on[t]
                if t not in picked:
                    log.append([th, t, "外す"])
        for t in list(off):
            if t not in picked:
                del off[t]
            elif max(np.nan_to_num([g((LONG, 0), t), g((SHORT, 0), t)], nan=-1)) >= RETURN:
                del off[t]
                log.append([th, t, "復帰"])
        have = [t for t in picked if t in now.index]
        coh = float(now[have].median())
        if ago is None or not coh >= MIN_COH:
            continue
        for t in sorted((t for t in have if t not in off), key=lambda t: now[t]):
            if all(g(k, t) < PAUSE for k in s) and sum(u not in off for u in have) > FLOOR:
                off[t] = {"since": session, "corr": round(g((LONG, 0), t), 2)}
                log.append([th, t, "休止"])
        need = max(ADD, coh - GAP)
        cand = [t for t in now[now >= need].sort_values(ascending=False).index
                if t in liquid and t not in picked and t not in on and g((LONG, BACK), t) >= need - CONFIRM]
        if x.get("match"):
            wanted[th] = (cand, max(3, int(len(picked) * SHARE)) - len(on), now)
    key = hashlib.sha256(json.dumps([[x["name"], x.get("match")] for x in themes]).encode()).hexdigest()[:12]
    checked = dict(prev.get("checked") or {}) if prev.get("words") == key else {}
    today = date.fromisoformat(session)
    checked = {t: r for t, r in checked.items() if (today - date.fromisoformat(r["on"])).days <= CACHE_DAYS}
    ask = sorted({t for cand, *_ in wanted.values() for t in cand} - set(checked))
    for t, text in (profiles(ask) if ask else {}).items():
        if text:
            checked[t] = {"on": session, "hits": _hits(text, themes)}
    for th, (cand, room, now) in wanted.items():
        ok = [t for t in cand if ((checked.get(t) or {}).get("hits") or {}).get(th, 0) >= HITS]
        for t in ok[:max(0, min(PER_REVIEW, room))]:
            auto[th][t] = {"since": session, "corr": round(float(now[t]), 2)}
            log.append([th, t, "追加"])
    hist = [h for h in prev.get("log") or [] if h["session"] != session] + [{"session": session, "changes": log}]
    return {"schema": "cross-themes-auto.1", "session": session, "words": key, "auto": {k: d for k, d in auto.items() if d},
            "paused": {k: d for k, d in paused.items() if d}, "log": hist[-KEEP_LOG:], "checked": checked}


def due(prev: dict | None, session: str) -> bool:
    return str((prev or {}).get("session", ""))[:7] < session[:7]


def run(frame: pd.DataFrame, session: str, themes: list[dict], major: dict[str, str], root: Path) -> dict | None:
    """The current overlay, reviewed first when a new month has started; any failure keeps the last one."""
    path = root / AUTO
    try:
        prev = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prev = None
    if not due(prev, session):
        return prev
    try:
        new = review(frame, session, themes, major, prev)
    except Exception as exc:
        print(f"theme review postponed: {exc!r}", flush=True)
        return prev
    if new is None:
        return prev
    path.write_text(json.dumps(new, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"theme review {session}: {len(new['log'][-1]['changes'])} changes", flush=True)
    return new
