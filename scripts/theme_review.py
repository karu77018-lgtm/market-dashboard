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

Whole themes come and go too:
  dictionary : seed/theme-dictionary.json holds many investable themes (name, note, words).  One is switched on when the
               liquid stocks whose business fits it move together: at least 5 names after dropping the weakest, mean
               pair correlation >= 0.30 now and >= 0.25 21 sessions ago, >= 0.15 above what their industries explain,
               at least half of the fitting names kept, and no more than half already inside one shown theme.
               Its members are then frozen as its picked list.  Off when the mean is under 0.20 now and 21 sessions ago.
  resting    : a hand-picked theme under 0.10 now and 21 sessions ago is folded away until it is 0.20 or more.
New ideas enter by one more entry in the dictionary; the stocks are found automatically.

Stable source: seed/business-words.json keeps, for every liquid stock, how often its business description matches each
theme (counts only, not the text).  Up to REFRESH stale or missing rows are renewed per review; when Yahoo is down the
stored counts are used, and no theme is switched on until 90% of the liquid stocks are covered
(the review then goes on at each refresh until they are).  Prices come from the frame, so `python scripts/theme_review.py --rebuild` recreates
everything from the published chart-data and the seeds alone.

Local walk-forward checks (today's lists and descriptions, so somewhat flattering; "moves together", not returns):
88% of added names still moved with the theme over the next 60 days (picked members 77%, price-only rule 81%); 28% of
paused ones came back within 60 days; 88% of switched-on dictionary themes kept a mean of 0.25 over the next 60 days.
Finding themes from words alone was tried and dropped: it kept returning "pizza", "paint" and "payroll".
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

AUTO, DICT, WORDS = "seed/cross-themes-auto.json", "seed/theme-dictionary.json", "seed/business-words.json"
LONG, SHORT, BACK = 120, 60, 21
ADD, GAP, CONFIRM, LEAVE = .50, .10, .05, .30
PAUSE, RETURN, MIN_COH = .10, .30, .30
HITS, PER_REVIEW, SHARE, FLOOR = 2, 2, .40, 5
MIN_PRICE, MIN_DV, CACHE_DAYS, REFRESH, KEEP_LOG = 5.0, 20e6, 120, 600, 12
ON, ON_AGO, EXCESS, KEPT, OVERLAP, OFF = .30, .25, .15, .50, .50, .20
SEED_LINK, MAX_SEED, MAX_THEMES = .25, 20, 20
REST, WAKE = .10, .20
COVER = .90          # share of liquid stocks with up-to-date word counts before themes may be switched on


def effective(themes: list[dict], auto: dict | None) -> list[dict]:
    """The picked lists plus switched-on dictionary themes, with the overlay applied; resting themes are left out."""
    a, p = ((auto or {}).get(k) or {} for k in ("auto", "paused"))
    rest, out = (auto or {}).get("resting") or {}, []
    for x in list(themes) + list((auto or {}).get("themes") or []):
        if x["name"] in rest:
            continue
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


def pairs(res: pd.DataFrame, industry: dict[str, str]) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """(pair correlations of liquid stocks, the part their industries do not explain, industry of each stock)."""
    c = res[[t for t in res if t in res.attrs["liquid"]]].corr(min_periods=45)
    a = c.to_numpy().copy()
    np.fill_diagonal(a, np.nan)
    ind = pd.Series([str(industry.get(t)) for t in c.columns], index=c.columns)
    codes, u = pd.factorize(ind)
    z = np.zeros((len(a), len(u)))
    z[np.arange(len(a)), codes] = 1
    ok = ~np.isnan(a)
    base = (z.T @ np.nan_to_num(a) @ z) / (z.T @ ok @ z + 20)      # few pairs: towards no industry effect
    return pd.DataFrame(a, c.index, c.columns), pd.DataFrame(a - base[codes][:, codes], c.index, c.columns), ind


def mean_link(a: pd.DataFrame, names) -> float:
    m = [t for t in names if t in a.columns]
    if len(m) < 3:
        return float("nan")
    v = a.loc[m, m].to_numpy()
    return float(np.nanmean(v)) if not np.isnan(v).all() else float("nan")


def gather(a: pd.DataFrame, names: list[str]) -> list[str]:
    """Drop the weakest name until everyone moves with the rest and the list is short enough."""
    m = [t for t in names if t in a.columns]
    while len(m) >= FLOOR:
        s = a.loc[m, m].mean(axis=1).fillna(-1)
        if s.min() >= SEED_LINK and len(m) <= MAX_SEED:
            return m
        m.remove(s.idxmin())
    return []


def fetch_profiles(tickers: list[str]) -> dict[str, tuple[str, str]]:
    """{ticker: (business description, industry)}; names Yahoo does not answer for are left out."""
    import yfinance as yf

    def one(t: str):
        try:
            i = yf.Ticker(t.replace(".", "-")).info
            return t, (i.get("longBusinessSummary") or "", i.get("industry") or "")
        except Exception:
            return t, None
    out: dict[str, tuple[str, str]] = {}
    refused = False
    with ThreadPoolExecutor(3) as ex:
        for k in range(0, len(tickers), 30):
            got = {t: r for t, r in ex.map(one, tickers[k:k + 30]) if r and r[0]}
            out.update(got)
            if not got:                       # refused: wait once, then stop; the rest follows on later refreshes
                if refused:
                    break
                refused = True
                time.sleep(20)
    return out


def _hits(text: str, themes: list[dict]) -> dict[str, int]:
    n = {x["name"]: len(re.findall(x["match"], text, re.I)) for x in themes if x.get("match")}
    return {k: v for k, v in n.items() if v}


def refresh_words(words: dict | None, liquid: list[str], first: set[str], themes: list[dict], session: str,
                  profiles=fetch_profiles, limit: int = REFRESH) -> dict:
    """Renew missing and stale rows (``first`` before others); rows made with other words count as stale but stay usable."""
    key = hashlib.sha256(json.dumps(sorted((x["name"], x.get("match") or "") for x in themes)).encode()).hexdigest()[:10]
    rows = dict((words or {}).get("rows") or {})
    today = date.fromisoformat(session)

    def rank(t: str) -> tuple:
        r = rows.get(t)
        return (r is not None, t not in first, r["on"] if r else "")
    old = [t for t in liquid if t not in rows or rows[t]["key"] != key
           or (today - date.fromisoformat(rows[t]["on"])).days > CACHE_DAYS]
    ask = sorted(old, key=rank)[:limit]
    for t, (text, ind) in (profiles(ask) if ask else {}).items():
        rows[t] = {"on": session, "key": key, "ind": ind, "hits": _hits(text, themes)}
    return {"schema": "business-words.1", "key": key, "rows": rows}


def review(frame: pd.DataFrame, session: str, themes: list[dict], major: dict[str, str], prev: dict | None,
           words: dict | None = None, dictionary: list[dict] = (), industry: dict[str, str] | None = None,
           profiles=fetch_profiles, limit: int = REFRESH) -> tuple[dict, dict] | None:
    """(new overlay, word counts), or None when the history is too short.  Uses data up to ``session`` only."""
    from cross_themes import TECH
    prev = prev or {}
    c, v = (frame.pivot_table(index="date", columns="ticker", values=k, aggfunc="last").sort_index() for k in ("close", "volume"))
    if len(c) < LONG + BACK + 1:
        return None
    known = {x["name"] for x in themes}
    own = [dict(x) for x in prev.get("themes") or [] if x["name"] not in known]      # switched on earlier
    n, names = len(c), {t for x in list(themes) + own for t in x["members"]}
    names |= {t for d in (prev.get("auto") or {}).values() for t in d}
    tech = {t for t, m in major.items() if str(m).startswith(TECH)}
    res = {(w, b): residuals(c, v, n - b, w, names, tech) for w in (LONG, SHORT) for b in (0, BACK)}
    liquid = res[LONG, 0].attrs["liquid"]
    auto = {k: dict(d) for k, d in (prev.get("auto") or {}).items()}
    paused = {k: dict(d) for k, d in (prev.get("paused") or {}).items()}
    log, wanted = [], {}
    rows = (words or {}).get("rows") or {}
    inds = {**{t: r.get("ind") for t, r in rows.items() if r.get("ind")}, **{t: i for t, i in (industry or {}).items() if i}}
    link, over, _ = pairs(res[LONG, 0], inds)
    link_ago, *_ = pairs(res[LONG, BACK], inds)
    resting = {k: d for k, d in (prev.get("resting") or {}).items() if k in known}
    for x in themes:
        # members below the liquidity floor are missing from the pair table; three liquid ones are enough to judge
        a, b, th = mean_link(link, x["members"]), mean_link(link_ago, x["members"]), x["name"]
        if th in resting and a >= WAKE:
            del resting[th]
            log.append([th, "", "再開"])
        elif th not in resting and a < REST and b < REST:
            resting[th] = {"since": session, "corr": round(a, 2)}
            log.append([th, "", "休眠"])
    for x in list(own):
        a, b = mean_link(link, x["members"]), mean_link(link_ago, x["members"])
        if not (a >= OFF or b >= OFF):
            own.remove(x)
            auto.pop(x["name"], None), paused.pop(x["name"], None)
            log.append([x["name"], "", "終了"])
    for x in list(themes) + own:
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
    every = list(themes) + [d for d in dictionary if d["name"] not in known]
    words = refresh_words(words, sorted(liquid), {t for cand, *_ in wanted.values() for t in cand}, every, session, profiles, limit)
    rows = words["rows"]

    def fits(th: str, t: str) -> bool:
        return ((rows.get(t) or {}).get("hits") or {}).get(th, 0) >= HITS
    for th, (cand, room, now) in wanted.items():
        for t in [t for t in cand if fits(th, t)][:max(0, min(PER_REVIEW, room))]:
            auto[th][t] = {"since": session, "corr": round(float(now[t]), 2)}
            log.append([th, t, "追加"])
    ready = sum((rows.get(t) or {}).get("key") == words["key"] for t in liquid) >= COVER * len(liquid)
    shown = [set(x["members"]) for x in effective(themes, {"auto": auto, "paused": paused, "resting": resting, "themes": own})]
    fresh = []
    for d in dictionary if ready else ():
        if d["name"] in known or any(d["name"] == x["name"] for x in own):
            continue
        base = [t for t in link.columns if fits(d["name"], t)]
        m = gather(link, base)
        if (not m or len(m) < KEPT * len(base) or not mean_link(link, m) >= ON or not mean_link(over, m) >= EXCESS
                or not mean_link(link_ago, m) >= ON_AGO or any(len(set(m) & k) > OVERLAP * len(m) for k in shown)):
            continue
        fresh.append((mean_link(over, m), d, m))
    for _, d, m in sorted(fresh, key=lambda f: -f[0])[:max(0, MAX_THEMES - len(own))]:
        own.append({"name": d["name"], "note": d["note"], "match": d["match"], "members": m, "since": session})
        log.append([d["name"], "", "新テーマ"])
    hist = [h for h in prev.get("log") or [] if h["session"] != session] + [{"session": session, "changes": log}]
    return {"schema": "cross-themes-auto.2", "session": session, "auto": {k: d for k, d in auto.items() if d},
            "paused": {k: d for k, d in paused.items() if d}, "resting": resting, "themes": own,
            "pending": bool(dictionary) and not ready, "log": hist[-KEEP_LOG:]}, words


def due(prev: dict | None, session: str) -> bool:
    """A new month, or word counts were still incomplete last time (then it goes on at each new session)."""
    last = str((prev or {}).get("session", ""))
    return last[:7] < session[:7] or bool((prev or {}).get("pending")) and last < session


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run(frame: pd.DataFrame, session: str, themes: list[dict], major: dict[str, str], root: Path,
        industry: dict[str, str] | None = None, force: bool = False, limit: int = REFRESH) -> dict | None:
    """The current overlay, reviewed first when a new month has started; any failure keeps the last one.
    ``force`` starts from an empty overlay (rebuild)."""
    prev = _read(root / AUTO)
    if not force and not due(prev, session):
        return prev
    try:
        new = review(frame, session, themes, major, None if force else prev, _read(root / WORDS),
                     (_read(root / DICT) or {}).get("themes") or [], industry, limit=limit)
    except Exception as exc:
        print(f"theme review postponed: {exc!r}", flush=True)
        return prev
    if new is None:
        return prev
    for name, data in zip((AUTO, WORDS), new):
        (root / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=name == WORDS), encoding="utf-8")
    print(f"theme review {session}: {len(new[0]['log'][-1]['changes'])} changes", flush=True)
    return new[0]


def published_frame(root: Path) -> pd.DataFrame:
    """OHLCV of the published chart-data shards (about one year)."""
    rows = [(t, *r[:6]) for f in sorted((root / "chart-data").glob("shard-*.json"))
            for t, bars in json.loads(f.read_text(encoding="utf-8")).items() for r in bars if len(r) > 5]
    frame = pd.DataFrame(rows, columns=["ticker", "date", "open", "high", "low", "close", "volume"])
    frame["date"] = pd.to_datetime(frame["date"])
    return frame


def cover_words(frame: pd.DataFrame, root: Path, session: str, limit: int = REFRESH, rounds: int = 5) -> float:
    """After a dictionary edit: renew the word counts in rounds (saved each time); returns the covered share."""
    from cross_themes import DEFS
    c, v = (frame.pivot_table(index="date", columns="ticker", values=k, aggfunc="last").sort_index() for k in ("close", "volume"))
    dv, last = (c * v).tail(50).mean(), c.iloc[-1]
    liquid = sorted(t for t in c.columns if dv[t] >= MIN_DV and last[t] >= MIN_PRICE)
    themes, share = _read(root / DEFS)["themes"], 0.0
    every = themes + [d for d in _read(root / DICT)["themes"] if d["name"] not in {x["name"] for x in themes}]
    for k in range(rounds):
        words = refresh_words(_read(root / WORDS), liquid, set(), every, session, limit=limit)
        (root / WORDS).write_text(json.dumps(words, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        share = sum((words["rows"].get(t) or {}).get("key") == words["key"] for t in liquid) / len(liquid)
        print(f"words round {k + 1}: {share:.0%} of {len(liquid)}", flush=True)
        if share >= .98:
            break
        if k + 1 < rounds:
            time.sleep(60)
    return share


def main() -> int:
    import argparse
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cross_themes as ct
    ap = argparse.ArgumentParser(description="横断テーマを公開データと辞書から作り直す")
    ap.add_argument("--root", default=".")
    ap.add_argument("--rebuild", action="store_true", help="forget the current overlay and start again")
    ap.add_argument("--limit", type=int, default=REFRESH, help="business descriptions to renew at most (0 = stored only)")
    ap.add_argument("--words", action="store_true", help="after a dictionary edit: only renew the word counts")
    a = ap.parse_args()
    root = Path(a.root)
    session = json.loads((root / "latest-manifest.json").read_text(encoding="utf-8"))["session_date"]
    if a.words:
        return 0 if cover_words(published_frame(root), root, session, a.limit) >= COVER else 1
    member = next((p for p in (root / "data/theme_membership.json", *sorted((root / "seed").glob("theme_membership_*.json"))) if p.is_file()), None)
    if member is None:
        print("theme membership not found (tar -xJf bootstrap/recovery-assets.tar.xz)")
        return 1
    st = ct.build(published_frame(root), root, session, ct.apply_overrides(_read(member), root), force=a.rebuild, limit=a.limit)
    print("no state written" if st is None else f"{len(st['themes'])} themes")
    return 0 if st else 1


if __name__ == "__main__":
    raise SystemExit(main())
