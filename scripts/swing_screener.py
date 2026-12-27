#!/usr/bin/env python3
"""Swing screener card for the Positions tab (display-only adapter).

It never changes MC57, V38, NQSAR, Massive, FRED or publication logic. The only
input is the already-acquired adjusted OHLCV frame. Signal research comes from
the 2015-2026 backtest (current listings, Yahoo daily data). Active allocation
is 5 names at an initial 20% of total equity from 2026-10-09; quoted portfolio
returns below are historical research, not a reproduced 5-name backtest:

Core (main strategy)
  Selection : trend template, 50-day dollar volume in the top 5% and 189-day
              return in the top 10% of the liquid universe (close >= $10 and
              50-day dollar volume >= $20M).
  Setup     : 10-day / 50-day average daily range <= 0.9 and
              5-day / 50-day average volume <= 0.9.
  No chase  : session change < +3%, previous session <= +3%, close within
              +12% of the 10-day average.
  Trade     : at most 5 positions; buy 20% of total equity at the
              close with an -8% stop, add the same amount at +10% and again at
              +20% (one name capped at 40% of equity), exit on a close below the
              21-day EMA of lows.

Theme slot (earnings-gap style entries)
  Gap up +5% to +20%, close >= +5%, volume 3-15x the 50-day average, close in
  the upper half of the range, above the 50-day average, 20-day average range
  3-7% and correlation-peer RS strength 50-90. 0.5% risk, -8% stop, exit
  after 60 sessions.

Descriptive only; no orders are generated.
"""
from __future__ import annotations

import html
import math

import numpy as np
import pandas as pd

from swing_allocation import GUARD_MA, GUARD_STOCK, GUARD_TS  # noqa: E402
from swing_allocation import (EFFECTIVE_DATE, MAX_NAMES, RULE_ID, SIZE_FROM, SIZE_LABEL,  # noqa: E402
                              SIZE_LOOKBACK, WEIGHT_BASE, WEIGHT_NEAR_HIGH, entry_weight, weight_text,
                              SLEEVE_NEAR_HIGH, SLEEVE_NORMAL, SLEEVE_WEAK, STOCK_CAP_LABEL, STOCK_CAP_NOW_LABEL)
from earnings_gate import chip as _er_chip  # noqa: E402
from swing_allocation import ER_DAYS  # noqa: E402
from backtest_summary import CURRENT as BT, PERIOD as BT_PERIOD, RECHECK_SHORT  # noqa: E402

CARD_ID = "mc57-swing-screener"
SECTION = '<section id="t-alloc">'

MIN_PRICE = 10.0
MIN_DV = 20e6
DV_PCT = 95
RS189_PCT = 90
MAX_VC = 0.9
MAX_VDRY = 0.9
MAX_CHG = 0.03
MAX_PREV_CHG = 0.03
MAX_EXT10 = 0.12
# 2026-11-24: skip 本命 whose 50-day up/down volume ratio is 1.4 or more (sessions from UD_FROM on).
# Local study research/scripts-2026-11: 本命 PF by the ratio better below it in 11 of 13 years; production
# engine 68.0% -> 75.1% a year (2015-20 57.3 -> 59.6, 2021-26 80.2 -> 94.0), max DD -29.9 -> -30.0;
# every cut 1.3-1.6 (50 days) and 1.4-1.6 (30 days) better.  Breakout health keeps the unfiltered signals.
MAX_UDVR = 1.4
UDVR_LEN = 50
UD_FROM = "2026-11-24"
UD_CHECK = "UD比1.4未満"
# 2026-11-27 (supporting condition, not a core one): skip 本命 whose close is less than 2x the 52-week low (+100% off the low; Minervini's Trend
# Template note "many of the best selections will be 100 percent ... above their 52-week low").
# Local study (production engine, 3,828 chart tickers, 2015-01..2026-11-13, UD filter on): 72.2% -> 80.3% a year
# (2015-20 56.9 -> 67.6, 2021-26 90.9 -> 96.0), max DD -30.4 -> -30.7; cuts +75%..+200% all better (75.6-81.9%).
# Same-day same-count random keeps (20 draws, matching the time spent in stocks): 72.4-78.4% (median 75.6), so
# about 3.4 points come from holding fewer stocks (more idle money in the TQQQ sleeve) and about 4.7 from the
# selection.  Stocks alone: 22.0% either way (same return on less capital).  Per signal better in 6 of 11 years.
# Breakout health keeps the unfiltered signals (as tested).
MIN_ABOVE_LOW = 1.0
LOW_FROM = "2026-11-27"
LOW_CHECK = "安値から+100%以上"
STOP = 0.08
CORE_RISK = WEIGHT_BASE * STOP
EP_RISK = 0.005
PEER_K = 15
PEER_WINDOW = 120


def _pivot(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    f = frame[["ticker", "date", "open", "high", "low", "close", "volume"]].copy()
    f["ticker"] = f["ticker"].astype(str).str.upper()
    f["date"] = pd.to_datetime(f["date"], errors="coerce")
    for c in ("open", "high", "low", "close", "volume"):
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f[f["date"].notna()].drop_duplicates(["ticker", "date"], keep="last")
    return {c: f.pivot(index="date", columns="ticker", values=c).sort_index()
            for c in ("open", "high", "low", "close", "volume")}


def _pct_rank(values: pd.Series, mask: pd.Series) -> pd.Series:
    v = values.where(mask)
    return v.rank(pct=True) * 100


LATE_LAGS = (1, 2)
LATE_MAX_UP = 0.03


def _states(c: pd.DataFrame, h: pd.DataFrame, l: pd.DataFrame, v: pd.DataFrame) -> callable:
    """Return a function giving the core-rule state for a (negative) row position."""
    ma10 = c.rolling(10).mean()
    ma50 = c.rolling(50).mean()
    ma150 = c.rolling(150).mean()
    ma200 = c.rolling(200).mean()
    hi252 = h.rolling(252, min_periods=200).max()
    lo252 = l.rolling(252, min_periods=200).min()
    dv50 = (c * v).rolling(50, min_periods=40).mean()
    dr = h / l - 1
    adr20 = dr.rolling(20).mean()
    vc = dr.rolling(10).mean() / dr.rolling(50).mean()
    v50 = v.rolling(50).mean()
    vdry = v.rolling(5).mean() / v50
    chg = (c / c.shift(1) - 1).round(9)  # an exact +3.00% must compare as 0.03, not 0.0300000001
    el21 = l.ewm(span=21, adjust=False).mean()
    up_v = v.where(c > c.shift(1), 0.0).rolling(UDVR_LEN).mean()
    dn_v = v.where(c < c.shift(1), 0.0).rolling(UDVR_LEN).mean()
    udvr = up_v / dn_v

    def at(k: int) -> dict:
        last = c.iloc[k]
        liquid = (last >= MIN_PRICE) & (dv50.iloc[k] >= MIN_DV)
        tt = (last > ma50.iloc[k]) & (ma50.iloc[k] > ma150.iloc[k]) & (ma150.iloc[k] > ma200.iloc[k]) \
            & (ma200.iloc[k] > ma200.iloc[k - 20]) & (last >= 0.75 * hi252.iloc[k])

        def ret(n: int) -> pd.Series:
            return last / c.iloc[k - n] - 1 if len(c) + k >= n else pd.Series(np.nan, index=c.columns)

        r189 = ret(189)
        r63 = ret(63)
        comp = 2 * r63 + ret(126) + r189 + ret(252)
        dv_pct = _pct_rank(dv50.iloc[k], liquid)
        rs189_pct = _pct_rank(r189, liquid)
        ext10 = last / ma10.iloc[k] - 1
        checks = {
            "収縮": vc.iloc[k] <= MAX_VC,
            "出来高減": vdry.iloc[k] <= MAX_VDRY,
            "当日+3%未満": chg.iloc[k] < MAX_CHG,
            "前日+3%以下": chg.iloc[k - 1] <= MAX_PREV_CHG,
        }
        timing = pd.Series(True, index=c.columns)
        for m in checks.values():
            timing &= m.fillna(False)
        selected = liquid & tt & (dv_pct >= DV_PCT) & (rs189_pct >= RS189_PCT)
        return {"last": last, "liquid": liquid, "tt": tt, "dv_pct": dv_pct, "rs189_pct": rs189_pct,
                "rs21_pct": _pct_rank(ret(21), liquid), "rs63_pct": _pct_rank(r63, liquid),
                "comp_pct": _pct_rank(comp, liquid), "vc": vc.iloc[k], "vdry": vdry.iloc[k],
                "chg": chg.iloc[k], "ext10": ext10, "el21": el21.iloc[k], "checks": checks,
                "timing": timing, "selected": selected, "signal": selected & timing,
                "adr20": adr20.iloc[k], "ma50": ma50.iloc[k], "v50_prev": v50.iloc[k - 1],
                "prev_chg": chg.iloc[k - 1], "udvr": udvr.iloc[k],
                # True = passes the up/down-volume check (missing data passes; from UD_FROM only)
                "ud_ok": ~(udvr.iloc[k] >= MAX_UDVR) if str(c.index[k].date()) >= UD_FROM
                else pd.Series(True, index=c.columns),
                "above_low": last / lo252.iloc[k] - 1,
                # True = at least +100% above the 52-week low (missing data passes; from LOW_FROM only)
                "low_ok": ~(last / lo252.iloc[k] - 1 < MIN_ABOVE_LOW) if str(c.index[k].date()) >= LOW_FROM
                else pd.Series(True, index=c.columns)}

    at.el21 = el21
    return at


STALE_DAYS = 60
PIVOT_LENGTHS = range(2, 11)


GOOD_POS = (0.50, 0.75)  # backtest sweet spot inside the HL structure
# 好位置リーダー (watch only, never added to the mechanical slots): outside today's 本命,
# trend template, 50-day dollar volume top 50%, RS189 and RS63 top 20%, weekly SAR bull
# flipped 0-8 completed weeks ago, inside the HL structure at 50-75%, setup OK.
# 2015-2026: ~19 names/yr, PF 2.12 (2.75 / 2.05 / 1.88 by period) excluding 本命 overlap;
# next-open re-check (2026-10-13): mixed into the 6 slots after the 本命 53.4% -> 53.6%, but lower in every
# other setup (2021-26 77.9% -> 67.9%, stocks only 28.7% -> 27.7%, QQQ sleeve 39.0% -> 36.9%); watch only.
GL_DV_PCT = 50
GL_RS189_PCT = 80
GL_RS63_PCT = 80
GL_SAR_MAX = 8
SAR_PARAMS = (0.02, 0.02, 0.08)  # weekly Parabolic SAR (start, increment, max)
TIER_ORDER = {"S": 0, "A": 1, "B": 2, "C": 3, "D": 4}


def psar_flags(h: np.ndarray, l: np.ndarray, c: np.ndarray, a0: float = 0.02, inc: float = 0.02,
               amax: float = 0.08) -> tuple[np.ndarray, np.ndarray]:
    """Parabolic SAR trend state per bar and bull-flip flags (Wilder, SAR capped by the prior two bars)."""
    n = len(c)
    up, flip = np.zeros(n, bool), np.zeros(n, bool)
    if n < 3:
        return up, flip
    bull = c[1] >= c[0]
    ep, s, af = (h[0], l[0], a0) if bull else (l[0], h[0], a0)
    up[0] = bull
    for i in range(1, n):
        s = s + af * (ep - s)
        if bull:
            s = min(s, l[i - 1], l[i - 2] if i >= 2 else l[i - 1])
            if l[i] < s:
                bull, s, ep, af = False, ep, l[i], a0
            elif h[i] > ep:
                ep, af = h[i], min(af + inc, amax)
        else:
            s = max(s, h[i - 1], h[i - 2] if i >= 2 else h[i - 1])
            if h[i] > s:
                bull, s, ep, af = True, ep, h[i], a0
                flip[i] = True
            elif l[i] < ep:
                ep, af = l[i], min(af + inc, amax)
        up[i] = bull
    return up, flip


def weekly_sar_state(high: pd.Series, low: pd.Series, close: pd.Series) -> tuple[bool | None, int | None]:
    """(bull?, completed weeks since the last bull flip) on completed W-FRI weeks only.

    A week is complete after its last session: Friday, or Thursday when that Friday is a holiday (as TradingView does)."""
    from market_calendar import last_session_of_week
    df = pd.DataFrame({"h": high, "l": low, "c": close}).dropna()
    if len(df) < 30:
        return None, None
    wk = df.index.to_period("W-FRI")
    agg = df.groupby(wk).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    if not last_session_of_week(df.index[-1]):  # the current week is not finished yet
        agg = agg.iloc[:-1]
    if len(agg) < 10:
        return None, None
    up, flip = psar_flags(agg["h"].to_numpy(float), agg["l"].to_numpy(float), agg["c"].to_numpy(float), *SAR_PARAMS)
    if not up[-1]:
        return False, None
    hits = np.where(flip)[0]
    return True, (int(len(flip) - 1 - hits[-1]) if len(hits) else None)


REGIME_MA = 200


def regime_from_market(path, session: str | None = None) -> dict | None:
    """Market regime for new entries: QQQ close above its 200-day average (from data/market_inputs.json).

    Returns None (= unknown, entries stay stopped) unless the last finite close is
    dated ``session`` and at least REGIME_MA finite closes exist.  Dates travel
    with their closes, so a stale close is never relabelled as today.
    """
    import json
    import math
    from pathlib import Path
    try:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))["series"]["QQQ"]
        pairs = []
        for r in rows:
            try:
                v = float(r["close"])
            except (TypeError, ValueError, KeyError):
                continue
            if math.isfinite(v) and v > 0 and r.get("date"):
                pairs.append((str(r["date"])[:10], v))
    except Exception:
        return None
    pairs.sort()
    if len(pairs) < REGIME_MA:
        return None
    if session is not None and pairs[-1][0] != session:
        return None
    closes = [v for _, v in pairs]
    ma = sum(closes[-REGIME_MA:]) / REGIME_MA
    out = {"on": closes[-1] > ma, "close": closes[-1], "ma": ma, "date": pairs[-1][0],
           "dist": closes[-1] / max(closes[-SIZE_LOOKBACK:]) - 1}  # against the 52-week closing high (first-buy size)
    out.update(guard_state(Path(path), pairs))
    return out


def guard_state(path, pairs: list[tuple[str, float]]) -> dict:
    """守りモード: VIX/VIX3M >= GUARD_TS and QQQ under its GUARD_MA-day line on the same session.

    Unknown VIX/VIX3M -> no guard (the rule only adds a defence; it never blocks on
    missing data).  Off while the TQQQ rule's 大底フル is on.
    """
    import json
    from pathlib import Path
    from swing_allocation import GUARD_MA, GUARD_TS
    day = pairs[-1][0]
    closes = [v for _, v in pairs]
    ma50 = sum(closes[-GUARD_MA:]) / GUARD_MA if len(closes) >= GUARD_MA else None
    ts = None
    try:
        series = json.loads(Path(path).read_text(encoding="utf-8"))["series"]

        def close_on(sym):
            for r in reversed(series.get(sym) or []):
                if str(r.get("date"))[:10] == day:
                    return float(r["close"])
            return None
        v, v3 = close_on("^VIX"), close_on("^VIX3M")
        ts = v / v3 if v and v3 else None
    except Exception:
        ts = None
    guard = bool(ts is not None and ma50 is not None and ts >= GUARD_TS and closes[-1] < ma50)
    from swing_allocation import GUARD_OFF_FROM
    if day >= GUARD_OFF_FROM:  # 守りモード retired on 2026-10-29 (no robust effect)
        return {"guard": False, "guard_raw": False, "ts": ts, "ma50": ma50, "guard_full": False}
    full = False
    if guard:
        try:
            import tqqq_rule
            full = bool(tqqq_rule.full_bottom_active(session=day))
        except Exception:
            full = False
    return {"guard": guard and not full, "guard_raw": guard, "ts": ts, "ma50": ma50, "guard_full": full}


def _guard_bar(reg: dict | None) -> str:
    from swing_allocation import GUARD_STOCK, GUARD_TS, GUARD_MA
    if not reg or reg.get("ts") is None:
        return ""
    ts, ma50 = reg.get("ts"), reg.get("ma50")
    if reg.get("guard"):
        return (f'<div class="sw-reg off"><b>守りモード：新規停止・個別株は{GUARD_STOCK:.0%}まで</b>　VIX÷VIX3M {ts:.2f}（{GUARD_TS}以上）'
                f'かつQQQが{GUARD_MA}日線 {_d(ma50)} の下。翌営業日の寄りで個別株を資産の{GUARD_STOCK:.0%}まで比例で売る</div>')
    if reg.get("guard_full"):
        return f'<div class="sw-reg on">守りモードの条件は成立（VIX÷VIX3M {ts:.2f}）だが、TQQQルールの大底フル中なので守らない</div>'
    return ""


def _regime_bar(reg: dict | None) -> str:
    return _regime_bar_base(reg) + _guard_bar(reg)


def _regime_bar_base(reg: dict | None) -> str:
    if not reg:
        return ('<div class="sw-reg off"><b>地合い：判定不可</b>　QQQの終値が取れないか、日付が今日と一致しません。'
                '確認できるまで本命は出さず監視だけ（持ち株は通常どおり手仕舞いのルール）</div>')
    gap = reg["close"] / reg["ma"] - 1
    if reg["on"]:
        return (f'<div class="sw-reg on">地合いOK：QQQ {_d(reg["close"])} は200日線 {_d(reg["ma"])} の'
                f'{_p(gap)}上。新規エントリー可</div>')
    return (f'<div class="sw-reg off"><b>地合い：新規停止</b>　QQQ {_d(reg["close"])} が200日線 {_d(reg["ma"])} を'
            f'{_p(gap)}下回っています。本命は出さず、持ち株は通常どおり手仕舞いのルールで管理。次の候補は監視を続ける</div>')


def _size_bar(reg: dict | None, session: str) -> str:
    """Today's first-buy size (from the SIZE_FROM publication on; before it, what the next one will use)."""
    dist = (reg or {}).get("dist")
    if dist is None:
        return ""
    w = entry_weight(max(session, SIZE_FROM), dist)
    near = w == WEIGHT_NEAR_HIGH
    lead = "" if session >= SIZE_FROM else "12/28の判定から："
    return (f'<div class="sw-size"><b>{lead}初回の大きさ 総資産の{weight_text(w)}</b>　QQQは52週高値から{_p(dist)}'
            f'（{"2%以内なので小さく買う" if near else "2%より下なので大きく買う"}）</div>')


def hl_side(r: dict) -> bool:
    """Inside the HL structure but in the lower half (HL->line 0-50%): the one weak entry zone."""
    pos = r.get("pos")
    return bool(r.get("inside")) and pos is not None and pos < 0.5


def buyable(r: dict) -> bool:
    """本命: all rule conditions met (caller) x weekly SAR bull x not in the HL-side zone x no report within 7 sessions."""
    return bool(r.get("sar_up")) and not hl_side(r) and not r.get("er_block")


def good_leader_ok(r: dict) -> bool:
    """Position/trend part of the 好位置リーダー rule (liquidity/RS/setup are checked by the caller)."""
    age, pos = r.get("sar_age"), r.get("pos")
    return (bool(r.get("sar_up")) and age is not None and 0 <= age <= GL_SAR_MAX
            and bool(r.get("inside")) and pos is not None and GOOD_POS[0] <= pos <= GOOD_POS[1])


def tier(r: dict) -> str:
    """Signal priority from the 2015-2026 ablation: weekly-SAR freshness first, then position."""
    up, age = r.get("sar_up"), r.get("sar_age")
    if not up:
        return "D"
    age = 99 if age is None else age
    if _good(r) and age <= 5:
        return "S"
    line, hl = r.get("pivot_line"), r.get("hl")
    if line is None or (isinstance(line, float) and math.isnan(line)) or not hl or hl >= line:
        return "D"
    if 2 <= age <= 5:
        return "A"
    if age <= 8:
        return "B"
    return "C"


def watch_bucket(r: dict) -> int:
    """Watch-list order from the forward test (value of watching = 10-day signal rate x result).

    S/A with 1 condition left (+4.3%/day) > B with 1 left (+2.1%) > S/A with 2 left (+0.9%)
    > other B or 1-left (~+0.5%) > the rest (~0%). Priority matters first; the count of
    missing conditions only matters as "1 left" vs more.
    """
    t, n = tier(r), len(r.get("missing", []))
    if t in ("S", "A") and n <= 1:
        return 0
    if t == "B" and n <= 1:
        return 1
    if t in ("S", "A") and n == 2:
        return 2
    if t == "B" or n <= 1:
        return 3
    return 4


def _sar_label(r: dict) -> tuple[str, str]:
    up, age = r.get("sar_up"), r.get("sar_age")
    if up is None:
        return "", ""
    if not up:
        return "週足SARベア", "old"
    if age is None or age >= 9:
        return f"週足SAR {age if age is not None else '9+'}週目・鮮度切れ", "old"
    if age == 0:
        return "週足SAR 転換週", "fresh0"
    if age == 1:
        return "週足SAR 1週目・様子見", "fresh0"
    if age <= 5:
        return f"週足SAR {age}週目・旬", "fresh"
    return f"週足SAR {age}週目", ""


def structure_detail(high: np.ndarray, low: np.ndarray) -> dict | None:
    """Like ``structure_pivot`` but with bar indices for drawing (ll_i, hl_i, line_i)."""
    n_bars = len(low)
    best = None
    for n in PIVOT_LENGTHS:
        roll = pd.Series(low).rolling(2 * n + 1, center=True).min().to_numpy()
        pivots = np.where((low == roll) & ~np.isnan(low))[0]
        confirm = {p + n: p for p in pivots if p + n < n_bars}
        prev, setup = None, None
        for t in range(n_bars):
            if setup is not None and low[t] < setup["hl"]:
                setup = None
            if t in confirm:
                p = confirm[t]
                if prev is not None and low[p] > low[prev]:
                    seg = high[prev:p + 1]
                    k = int(np.nanargmax(seg))
                    setup = {"line": float(seg[k]), "hl": float(low[p]), "ll": float(low[prev]),
                             "ll_i": int(prev), "hl_i": int(p), "line_i": int(prev + k)}
                prev = p
        if setup is not None and (best is None or setup["line"] < best["line"]):
            best = setup
    return best


def structure_pivot(high: np.ndarray, low: np.ndarray) -> tuple[float, float]:
    """LL->HL structure on the last bar: (pivot line, HL) of the tightest valid setup.

    For each pivot length n in 2..10 a pivot low at bar p is the lowest low of p-n..p+n and is
    only known at bar p+n. When a confirmed pivot low is higher than the previous one (LL->HL),
    the highest high between them is the pivot line. The setup is invalidated once a later low
    breaks the HL. Among the valid setups on the last bar the lowest pivot line is chosen.
    Returns (nan, nan) when no valid setup exists.
    """
    d = structure_detail(high, low)
    return (float("nan"), float("nan")) if d is None else (d["line"], d["hl"])


def write_structure(frame: pd.DataFrame, out_path) -> int:
    """chart-data/structure.json: LL/HL/pivot line per ticker for the candle overlay."""
    import json
    from pathlib import Path
    out = {}
    for ticker, g in frame.sort_values("date").groupby("ticker", sort=True):
        g = g.dropna(subset=["open", "high", "low", "close"]).tail(260)
        if len(g) < 30:
            continue
        d = structure_detail(g["high"].to_numpy(dtype=float), g["low"].to_numpy(dtype=float))
        if d is None:
            continue
        dates = g["date"].dt.strftime("%Y-%m-%d").to_numpy()
        out[str(ticker)] = {"line": round(d["line"], 4), "hl": round(d["hl"], 4), "ll": round(d["ll"], 4),
                            "lld": dates[d["ll_i"]], "hld": dates[d["hl_i"]], "lined": dates[d["line_i"]]}
    Path(out_path).write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return len(out)


def evaluate(frame: pd.DataFrame) -> dict:
    p = _pivot(frame)
    o, h, l, c, v = p["open"], p["high"], p["low"], p["close"], p["volume"]
    if len(c) < 260:
        return {"session": str(c.index[-1].date()) if len(c) else "", "core": [], "late": [], "watch": [],
                "ep": [], "universe": 0, "reason": "history_short", "study": []}
    state = _states(c, h, l, v)
    s = state(-1)
    last, liquid, tt, chg = s["last"], s["liquid"], s["tt"], s["chg"]
    selected, timing, checks = s["selected"], s["timing"], s["checks"]
    ud_ok = s["ud_ok"].fillna(True).astype(bool)
    low_ok = s["low_ok"].fillna(True).astype(bool)
    extra_ok = ud_ok & low_ok
    s_day = str(c.index[-1].date())

    # Consecutive sessions meeting the selection rules (capped just above the stale threshold).
    today_sel = list(selected[selected].index)
    streak = {t: 0 for t in today_sel}
    alive = set(today_sel)
    for back in range(1, STALE_DAYS + 2):
        if not alive:
            break
        sel_k = state(-back)["selected"] if back > 1 else selected
        for t in list(alive):
            if bool(sel_k.get(t, False)):
                streak[t] += 1
            else:
                alive.discard(t)
    struct_cache: dict[str, tuple[float, float]] = {}

    def struct(t: str) -> tuple[float, float]:
        if t not in struct_cache:
            hh, ll = h[t].to_numpy(dtype=float)[-260:], l[t].to_numpy(dtype=float)[-260:]
            struct_cache[t] = structure_pivot(hh, ll)
        return struct_cache[t]

    def pct_int(v) -> int | None:
        return None if pd.isna(v) else int(round(float(v)))

    def row(t: str, st: dict) -> dict:
        px = float(st["last"][t])
        line, hl = struct(t)
        inside = bool(not math.isnan(line) and px <= line)
        pos = (px - hl) / (line - hl) if inside and line > hl else None
        return {"ticker": t, "close": px, "rs189": int(round(st["rs189_pct"][t])),
                "rs21": pct_int(st["rs21_pct"].get(t)), "rs63": pct_int(st["rs63_pct"].get(t)),
                "pivot_line": line, "hl": hl, "inside": inside, "pos": pos, "streak": streak.get(t),
                "dv": int(round(st["dv_pct"][t])), "vc": float(st["vc"][t]), "vdry": float(st["vdry"][t]),
                "chg": float(st["chg"][t]), "prev_chg": float(st["prev_chg"][t]),
                "ext10": float(st["ext10"][t]), "el21": float(st["el21"][t]),
                "udvr": None if pd.isna(st["udvr"].get(t)) else float(st["udvr"][t]),
                "above_low": None if pd.isna(st["above_low"].get(t)) else float(st["above_low"][t]),
                "stop": px * (1 - STOP), "add": px * 1.10, "add2": px * 1.20, "be": px * 1.25,
                **dict(zip(("sar_up", "sar_age"), sar_state(t)))}

    sar_cache: dict[str, tuple] = {}

    def sar_state(t: str) -> tuple:
        if t not in sar_cache:
            try:
                sar_cache[t] = weekly_sar_state(h[t], l[t], c[t])
            except Exception:
                sar_cache[t] = (None, None)
        return sar_cache[t]

    def was_buyable(t: str, lag: int) -> bool:
        """本命 conditions on the signal day itself, using only data up to that day."""
        end = len(c) - lag
        hh = h[t].to_numpy(dtype=float)[:end][-260:]
        ll = l[t].to_numpy(dtype=float)[:end][-260:]
        px = float(c[t].iloc[end - 1])
        line, hl = structure_pivot(hh, ll)
        inside = bool(not math.isnan(line) and px <= line)
        pos = (px - hl) / (line - hl) if inside and line > hl else None
        try:
            up, _ = weekly_sar_state(h[t].iloc[:end], l[t].iloc[:end], c[t].iloc[:end])
        except Exception:
            up = None
        return buyable({"inside": inside, "pos": pos, "sar_up": up})

    rank = lambda r: TIER_ORDER[tier(r)]
    core = [row(t, s) for t in selected[selected & timing & extra_ok].index]
    core.sort(key=lambda r: (rank(r), not r["inside"], -r["rs189"]))

    # Late entries: signal 1-2 sessions ago, not re-signalled today, still near the signal close,
    # no stop or 21EMA-low exit since, still selected, and today's no-chase checks pass.
    late, seen = [], {r["ticker"] for r in core}
    nochase = chg < MAX_CHG
    for lag in LATE_LAGS:
        past = state(-1 - lag)
        # the check follows the publication date: late entries listed from UD_FROM on are checked too
        past_ok = past["signal"] & (~(past["udvr"] >= MAX_UDVR) if s_day >= UD_FROM else True)
        past_ok = past_ok & (~(past["above_low"] < MIN_ABOVE_LOW) if s_day >= LOW_FROM else True)
        for t in past_ok[past_ok].index:
            if t in seen or not bool(selected.get(t, False)) or not bool(nochase.get(t, False)):
                continue
            base = float(past["last"][t])
            after = slice(len(c) - lag, len(c))
            lows = l[t].iloc[after]
            closes = c[t].iloc[after]
            if (lows <= base * (1 - STOP)).any() or (closes < state.el21[t].iloc[after]).any():
                continue
            if float(last[t]) > base * (1 + LATE_MAX_UP):
                continue
            if not was_buyable(t, lag):
                continue  # it was not a 本命 on its own signal day (SAR / HL position then)
            r = row(t, s)
            r.update({"signal_date": str(c.index[-1 - lag].date()), "signal_close": base,
                      "from_signal": float(last[t]) / base - 1, "lag": lag})
            late.append(r)
            seen.add(t)
    late.sort(key=lambda r: (rank(r), r["lag"], -r["rs189"]))

    watch = []
    for t in selected[selected & ~(timing & extra_ok)].index:
        if t in seen:
            continue
        r = row(t, s)
        r["missing"] = [k for k, m in checks.items() if not bool(m.get(t, False))]
        if not bool(ud_ok.get(t, True)):
            r["missing"].append(UD_CHECK)
        if not bool(low_ok.get(t, True)):
            r["missing"].append(LOW_CHECK)
        watch.append(r)
    watch.sort(key=lambda r: (watch_bucket(r), rank(r), -r["rs189"]))

    # 好位置リーダー (watch only): leaders just outside the 本命 selection sitting at a good position.
    glead, glead_near = [], []
    # Overlap with the other sections is removed in card_html, after their final
    # classification (a core name that ends up "買わない" must stay eligible here).
    taken: set[str] = set()
    gl_mask = liquid & tt & (s["dv_pct"] >= GL_DV_PCT) & (s["rs189_pct"] >= GL_RS189_PCT) \
        & (s["rs63_pct"] >= GL_RS63_PCT)
    for t in gl_mask[gl_mask.fillna(False)].index:
        if t in taken:
            continue
        r = row(t, s)
        if not good_leader_ok(r):
            continue
        r["missing"] = [k for k, m in checks.items() if not bool(m.get(t, False))]
        if not r["missing"]:
            glead.append(r)
        elif len(r["missing"]) == 1:
            glead_near.append(r)
    glead.sort(key=lambda r: (r["sar_age"], -r["rs189"]))
    glead_near.sort(key=lambda r: (r["sar_age"], -r["rs189"]))

    # Theme slot: earnings-gap style entries with correlation-peer strength 50-90.
    adr20, ma50 = s["adr20"], s["ma50"]
    gap = o.iloc[-1] / c.iloc[-2] - 1
    volx = v.iloc[-1] / s["v50_prev"]
    rng = (h.iloc[-1] - l.iloc[-1]).replace(0, np.nan)
    clv = (last - l.iloc[-1]) / rng
    ep_mask = liquid & (gap >= 0.05) & (gap <= 0.20) & (chg >= 0.05) & (volx >= 3) & (volx <= 15) \
        & (clv >= 0.5) & (last > ma50) & (adr20 >= 0.03) & (adr20 < 0.07)
    ep = []
    if ep_mask.any():
        peer = _peer_scores(c, liquid, s["comp_pct"], list(ep_mask[ep_mask].index))
        for t in ep_mask[ep_mask].index:
            ps = peer.get(t)
            if ps is None or not (50 <= ps < 90):
                continue
            ep.append({"ticker": t, "close": float(last[t]), "gap": float(gap[t]), "chg": float(chg[t]),
                       "volx": float(volx[t]), "peer": int(round(ps)), "adr": float(adr20[t]),
                       "stop": float(last[t] * (1 - STOP)), "tt": bool(tt[t])})
        ep.sort(key=lambda r: -r["peer"])
    return {"session": str(c.index[-1].date()), "core": core, "late": late, "watch": watch, "ep": ep,
            "glead": glead, "glead_near": glead_near,
            "universe": int(liquid.sum()), "selected": int(selected.sum()), "study": study_groups(s)}


# Option-wall study groups (comparison only, never displayed on the card):
# the rule's liquidity tier, near-candidates without the liquidity condition,
# and short/medium-term RS leaders where option flow is most active.
STUDY_GROUPS = (("dv", None), ("rs189", 40), ("rs63", 30), ("rs21", 30))


def study_groups(s: dict) -> list[tuple[str, float, str]]:
    liquid, last = s["liquid"], s["last"]
    pools = {
        "dv": s["dv_pct"][liquid & (s["dv_pct"] >= DV_PCT)],
        "rs189": s["rs189_pct"][liquid & s["tt"]],
        "rs63": s["rs63_pct"][liquid],
        "rs21": s["rs21_pct"][liquid],
    }
    out: list[tuple[str, float, str]] = []
    seen: set[str] = set()
    for grp, cap in STUDY_GROUPS:
        taken = 0
        for t in pools[grp].dropna().sort_values(ascending=False).index:
            if cap is not None and taken >= cap:
                break
            if t in seen or pd.isna(last[t]):
                continue
            out.append((t, float(last[t]), grp))
            seen.add(t)
            taken += 1
    return out


def _peer_scores(c: pd.DataFrame, liquid: pd.Series, comp_pct: pd.Series, targets: list[str]) -> dict:
    """Mean composite-RS percentile of the 15 most correlated liquid stocks (last 120 sessions)."""
    rets = np.log(c / c.shift(1)).iloc[-PEER_WINDOW:]
    cols = [t for t in rets.columns if bool(liquid.get(t, False)) and rets[t].isna().sum() <= 10]
    if len(cols) < PEER_K + 1:
        return {}
    R = rets[cols].fillna(0.0).to_numpy()
    R = (R - R.mean(0)) / (R.std(0) + 1e-9)
    idx = {t: i for i, t in enumerate(cols)}
    cp = comp_pct.reindex(cols).to_numpy()
    out = {}
    for t in targets:
        if t not in idx:
            continue
        corr = (R.T @ R[:, idx[t]]) / R.shape[0]
        corr[idx[t]] = -np.inf
        top = np.argsort(-corr)[:PEER_K]
        vals = cp[top]
        vals = vals[~np.isnan(vals)]
        if len(vals):
            out[t] = float(vals.mean())
    return out


STYLE = """
<style id="mc57-swing-screener-style">
#mc57-swing-screener .sw-sum{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 8px}
#mc57-swing-screener .sw-sum span{font-size:11px;border-radius:999px;padding:2px 9px;background:#e6e4dd;color:#4d4a40;font-weight:700}
#mc57-swing-screener .sw-sum b{font-size:13px;margin-left:3px;color:#1c1b19}
#mc57-swing-screener .sw-sec{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:14px 0 6px;font-weight:800;font-size:13px}
#mc57-swing-screener .sw-sec small{font-weight:600;color:#6f6c62;font-size:11px;margin-left:6px}
#mc57-swing-screener .sw-t{background:#fbfaf7;border:1px solid #e3e1db;border-left:4px solid #23824d;border-radius:10px;padding:9px 10px 8px;margin:7px 0;cursor:pointer}
#mc57-swing-screener .sw-t:active{background:#ecebe6}
#mc57-swing-screener .sw-t.late{border-left-color:#7aa37d}
#mc57-swing-screener .sw-t.ep{border-left-color:#3774d3}
#mc57-swing-screener .sw-t.gl{border-left-color:#a7c96b}
#mc57-swing-screener .sw-top{display:flex;align-items:baseline;gap:8px}
#mc57-swing-screener .sw-tk{font-size:17px;font-weight:800;letter-spacing:.2px}
#mc57-swing-screener .sw-px{font-size:13px;font-variant-numeric:tabular-nums;color:#33312a}
#mc57-swing-screener .sw-ch{font-size:12px;font-weight:700;font-variant-numeric:tabular-nums}
#mc57-swing-screener .up{color:#18813e}#mc57-swing-screener .dn{color:#b42222}
#mc57-swing-screener .sw-rs{margin-left:auto;text-align:right;line-height:1}
#mc57-swing-screener .sw-rs b{font-size:17px;font-weight:800;font-variant-numeric:tabular-nums}
#mc57-swing-screener .sw-rs span{display:block;font-size:9px;color:#6f6c62;margin-top:2px}
#mc57-swing-screener .sw-chips{display:flex;flex-wrap:wrap;gap:4px;margin-top:5px}
#mc57-swing-screener .sw-c{font-size:10.5px;font-weight:700;border-radius:5px;padding:1px 6px;white-space:nowrap;background:#ecebe6;color:#55524a}
#mc57-swing-screener .sw-chips .sw-c{max-width:100%;white-space:normal;overflow-wrap:anywhere}
#mc57-swing-screener .sw-c.hl{background:#e3f1e7;color:#1f6b3f;border:1px solid #9fcdb0}
#mc57-swing-screener .sw-c.old{background:#f6e3dc;color:#9a3f2b}
#mc57-swing-screener .sw-c.miss{background:#f3ecd6;color:#6b5a1e}
#mc57-swing-screener .sw-c.ep{background:#e2ebfa;color:#2a5aa8}
#mc57-swing-screener .sw-lv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;margin-top:8px}
#mc57-swing-screener .sw-lv div{background:#f0efeb;border-radius:6px;padding:4px 5px;min-width:0}
#mc57-swing-screener .sw-lv i{display:block;font-style:normal;font-size:9.5px;color:#6f6c62;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mc57-swing-screener .sw-lv b{display:block;font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mc57-swing-screener .sw-lv .stop b{color:#b42222}
#mc57-swing-screener .sw-bar{position:relative;height:6px;border-radius:3px;background:#e6e4dd;margin:12px 4px 3px}
#mc57-swing-screener .sw-bar .in{position:absolute;top:0;bottom:0;background:#bfdcc8;border-radius:3px}
#mc57-swing-screener .sw-bar .zone{position:absolute;top:0;bottom:0;background:#4c9a68;border-radius:2px}
#mc57-swing-screener .sw-bl .g{color:#1f6b3f;font-weight:800}
#mc57-swing-screener .sw-c.good{background:#23824d;color:#fff}
#mc57-swing-screener .sw-bar .mk{position:absolute;top:-4px;width:3px;height:14px;margin-left:-1px;background:#1c1b19;border-radius:2px}
#mc57-swing-screener .sw-bl{display:flex;justify-content:space-between;font-size:10px;color:#55524a;font-variant-numeric:tabular-nums}
#mc57-swing-screener .sw-ogood{margin-top:4px;font-size:10.5px;font-weight:800;color:#17683f;background:#e2f0e6;border-radius:6px;padding:2px 6px;display:inline-block}
#mc57-swing-screener .sw-opt{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;margin-top:4px}
#mc57-swing-screener .sw-opt div{background:#eeebf7;border-radius:6px;padding:4px 5px;min-width:0}
#mc57-swing-screener .sw-opt i{display:block;font-style:normal;font-size:9.5px;color:#5d5591;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mc57-swing-screener .sw-opt b{display:block;font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#mc57-swing-screener .sw-opt em{font-style:normal;font-weight:600;font-size:10.5px;color:#55524a}
#mc57-swing-screener .sw-olow{font-size:10px;color:#9a3f2b;margin-top:2px}
#mc57-swing-screener .sw-ft{font-size:10.5px;color:#6f6c62;margin-top:5px;font-variant-numeric:tabular-nums}
#mc57-swing-screener .sw-w{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;border-top:1px solid #e3e1db;padding:7px 2px;cursor:pointer}
#mc57-swing-screener .sw-w:active{background:#ecebe6}
#mc57-swing-screener .sw-w .sw-tk{font-size:14px}
#mc57-swing-screener .sw-w .sw-chips{flex-basis:100%;margin-top:0}
#mc57-swing-screener .sw-c.tier{color:#fff;font-weight:800}
#mc57-swing-screener .sw-c.tS{background:#1a6b3c}#mc57-swing-screener .sw-c.tA{background:#2f8f57}
#mc57-swing-screener .sw-c.tB{background:#8a8574}#mc57-swing-screener .sw-c.tC{background:#a8a293}#mc57-swing-screener .sw-c.tD{background:#b9876f}
#mc57-swing-screener .sw-c.fresh{background:#e3f1e7;color:#1f6b3f;border:1px solid #9fcdb0}
#mc57-swing-screener .sw-c.fresh0{background:#f3ecd6;color:#6b5a1e}
#mc57-swing-screener .sw-reg{font-size:11.5px;border-radius:8px;padding:6px 9px;margin:0 0 8px;line-height:1.5}
#mc57-swing-screener .sw-size{font-size:11.5px;border-radius:8px;padding:6px 9px;margin:0 0 8px;line-height:1.5;background:#ecebe6;color:#46443d}
#mc57-swing-screener .sw-reg.on{background:#e3f1e7;color:#1f6b3f}
#mc57-swing-screener .sw-reg.off{background:#f6e3dc;color:#8a2f1d;border:1px solid #e3b4a3}
#mc57-swing-screener .sw-reg.na{background:#ecebe6;color:#6f6c62}
#mc57-swing-screener .sw-t.nx{border-left-color:#6f93c4;background:#fdfdfb}
#mc57-swing-screener .sw-c.nx{background:#e6edf7;color:#2c5288}
#mc57-swing-screener .sw-c.nx.one{background:#2c5288;color:#fff}
#mc57-swing-screener .sw-c.need{background:#f1f4f8;color:#3c4a5e;border:1px solid #dbe3ee;font-weight:600}
#mc57-swing-screener .sw-t.gw{border-left-color:#b9a24a}
#mc57-swing-screener .sw-need{font-size:11px;font-weight:800;color:#6b5a1e;margin-top:6px}
#mc57-swing-screener .sw-c.good-o{background:#e3f1e7;color:#1f6b3f}
#mc57-swing-screener .sw-sum span.on{background:#23824d;color:#fff}#mc57-swing-screener .sw-sum span.on b{color:#fff}
#mc57-swing-screener .sw-fold{margin:12px 0 4px;border:1px solid #e3e1db;border-radius:10px;background:#f6f5f1;padding:0 8px}
#mc57-swing-screener .sw-fold summary{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:9px 2px;font-weight:800;font-size:13px;cursor:pointer;list-style:none}
#mc57-swing-screener .sw-fold summary::-webkit-details-marker{display:none}
#mc57-swing-screener .sw-fold summary small{font-weight:600;color:#6f6c62;font-size:11px;margin-left:6px}
#mc57-swing-screener .sw-fold summary b{white-space:nowrap;flex:0 0 auto;font-size:12px;background:#e6e4dd;border-radius:999px;padding:1px 8px}
#mc57-swing-screener .sw-fold summary b::after{content:' ▸'}
#mc57-swing-screener .sw-fold[open] summary b::after{content:' ▾'}
#mc57-swing-screener .sw-empty{font-size:12px;color:#6f6c62;padding:2px 2px 4px}
#mc57-swing-screener .sw-hint{font-size:10.5px;color:#6f6c62;margin:-2px 0 4px}
</style>"""


def _p(v: float) -> str:
    return f"{v * 100:+.1f}%"


def _d(v: float) -> str:
    return "—" if v is None or (isinstance(v, float) and math.isnan(v)) else f"${v:,.2f}"


def _ratio(v: float) -> str:
    text = f"{v:.3f}"
    return f"{v:.4f}" if text == "0.900" else text


def _miss_label(name: str, r: dict) -> str:
    """Current value -> value needed, for one unmet timing condition."""
    if name == "収縮":
        return f"値幅 {_ratio(r['vc'])} → 0.90以下"
    if name == "出来高減":
        return f"出来高 {_ratio(r['vdry'])} → 0.90以下"
    if name == "当日+3%未満":
        return f"当日 {r['chg'] * 100:+.2f}% → +3%未満"
    if name == "前日+3%以下":
        return f"前日 {r['prev_chg'] * 100:+.2f}% → +3%以下"
    if name == "10日線+12%以内":
        return f"10日線 {r['ext10'] * 100:+.2f}% → +12%以内"
    if name == UD_CHECK:
        return f"UD比 {_ratio(r['udvr'])} → 1.40未満"
    if name == LOW_CHECK:
        return f"52週安値から {r['above_low'] * 100:+.0f}% → +100%以上"
    return name


def _pct_left(v: float) -> str:
    x = (1 - MAX_VC / v) * 100
    return f"{x:.2f}%" if x < 1 else f"{x:.1f}%"


def _need(name: str, r: dict) -> str:
    """Remaining condition, framed as how close it is (watch tiles)."""
    if name == "収縮":
        return f"値幅 {_ratio(r['vc'])} → 0.90（あと{_pct_left(r['vc'])}縮小）"
    if name == "出来高減":
        return f"出来高 {_ratio(r['vdry'])} → 0.90（あと{_pct_left(r['vdry'])}減）"
    if name == "当日+3%未満":
        return f"当日 {r['chg'] * 100:+.2f}% → 明日+3%未満なら解消"
    if name == "前日+3%以下":
        if r["chg"] <= MAX_PREV_CHG:
            return f"前日 {r['prev_chg'] * 100:+.2f}% → 明日解消（今日{r['chg'] * 100:+.1f}%）"
        return f"前日 {r['prev_chg'] * 100:+.2f}% → +3%以下"
    if name == "10日線+12%以内":
        return f"10日線 {r['ext10'] * 100:+.1f}% → +12%以内まで押し待ち"
    if name == UD_CHECK:
        return f"UD比 {_ratio(r['udvr'])} → 1.40未満（上昇日の出来高が多すぎる）"
    if name == LOW_CHECK:
        return f"52週安値から {r['above_low'] * 100:+.0f}% → +100%以上（底からの上げがまだ小さい）"
    return name


def _rs3(r: dict) -> str:
    f = lambda v: "—" if v is None else str(v)
    return f"RS 21・63・189 {f(r.get('rs21'))}・{f(r.get('rs63'))}・{r['rs189']}"


def _ch(v: float) -> str:
    return f'<span class="sw-ch {"up" if v >= 0 else "dn"}">{_p(v)}</span>'


def _chips(r: dict, extra: str = "", er: bool = False) -> str:
    out = [_er_chip(r, er)]
    if r.get("sar_up") is not None:
        t = tier(r)
        out.append(f'<span class="sw-c tier t{t}">優先{t}</span>')
        text, cls = _sar_label(r)
        out.append(f'<span class="sw-c {cls}">{text}</span>')
    if _good(r):
        out.append('<span class="sw-c good">好位置</span>')
    if r.get("inside"):
        out.append('<span class="sw-c hl">HL構造・ライン下</span>')
    if _stage_chip(r):
        out.append(_stage_chip(r))
    st = r.get("streak")
    if st is not None and st > STALE_DAYS:
        out.append(f'<span class="sw-c old">選定{STALE_DAYS}日超</span>')
    elif st:
        out.append(f'<span class="sw-c">選定{st}日目</span>')
    f = lambda v: "—" if v is None else str(v)
    out.append(f'<span class="sw-c">RS21 {f(r.get("rs21"))}・63 {f(r.get("rs63"))}</span>')
    return f'<div class="sw-chips">{"".join(out)}{extra}</div>'




def add_stage(rows: list[dict], frame: pd.DataFrame) -> None:
    """r["stage"] = (Weinstein stage, weeks in it), last finished week: the ステージ tab's own rule. Display only."""
    from market_calendar import last_session_of_week
    from stage_map import weekly_stage, weeks_in_stage
    want = {r["ticker"] for r in rows}
    f = frame[frame["ticker"].isin(want)].dropna(subset=["close"]).drop_duplicates(["date", "ticker"], keep="last")
    c = f.pivot(index="date", columns="ticker", values="close").sort_index()
    if c.empty:
        return
    c.index = pd.to_datetime(c.index)
    last = pd.Timestamp(frame["date"].max())
    week = c.resample("W-FRI").last()
    st, _, shown = weekly_stage(week)
    n = weeks_in_stage(st)
    k = len(week) - 1 if last_session_of_week(last) else len(week) - 2
    if k < 0:
        return
    for r in rows:
        t = r["ticker"]
        if t in st.columns and bool(shown[t].iloc[k]) and int(st[t].iloc[k]):
            r["stage"] = (int(st[t].iloc[k]), int(n[t].iloc[k]))


def stage_phase(weeks: int) -> str:
    """Stage 2 by weeks, the same cuts as the ステージ tab (7 / 21)."""
    return "初期" if weeks <= 7 else "中期" if weeks <= 21 else "後期"


def _stage_chip(r: dict) -> str:
    if not r.get("stage"):
        return ""
    s, n = r["stage"]
    if s != 2:
        return f'<span class="sw-c">ステージ{s} {n}週</span>'
    ph = stage_phase(n)
    cls = " fresh" if ph == "初期" else " old" if ph == "後期" and r.get("missing") else ""
    return f'<span class="sw-c{cls}">ステージ2 {ph} {n}週</span>'


def _good(r: dict) -> bool:
    pos = r.get("pos")
    return pos is not None and GOOD_POS[0] <= pos <= GOOD_POS[1]


def _top(r: dict, right: str) -> str:
    e = html.escape
    return (f'<div class="sw-top"><span class="sw-tk">{e(r["ticker"])}</span>'
            f'<span class="sw-px">{_d(r["close"])}</span>{_ch(r["chg"])}{right}</div>')


def _rs_box(r: dict) -> str:
    return f'<div class="sw-rs"><b>{r["rs189"]}</b><span>RS189</span></div>'


def _levels(r: dict) -> str:
    cell = lambda cls, label, v: f'<div class="{cls}"><i>{label}</i><b>{_d(v)}</b></div>'
    return ('<div class="sw-lv">' + cell("stop", "損切り −8%", r["stop"]) + cell("", "安値21EMA", r["el21"])
            + cell("", "買い増し +10%", r["add"])
            + cell("", "買い増し +20%", r.get("add2", r["close"] * 1.20)) + '</div>')


def _struct_line(r: dict) -> str:
    """Price position between the HL (structure break) and the pivot line."""
    line, hl = r.get("pivot_line"), r.get("hl")
    if line is None or (isinstance(line, float) and math.isnan(line)) or not hl or hl >= line:
        return '<div class="sw-ft">HL構造なし（安値の切り上げ未確認）</div>'
    px = r["close"]
    lo, hi = min(hl, px), max(line, px)
    pos = lambda x: (x - lo) / (hi - lo) * 100 if hi > lo else 50
    z0, z1 = (hl + (line - hl) * f for f in GOOD_POS)
    mid = (f'<span class="{"g" if _good(r) else ""}">位置 {r["pos"] * 100:.0f}%</span>'
           if r.get("pos") is not None else "")
    return (f'<div class="sw-bar"><div class="in" style="left:{pos(hl):.1f}%;width:{pos(line) - pos(hl):.1f}%"></div>'
            f'<div class="zone" style="left:{pos(z0):.1f}%;width:{pos(z1) - pos(z0):.1f}%"></div>'
            f'<div class="mk" style="left:{pos(px):.1f}%"></div></div>'
            f'<div class="sw-bl"><span>HL {_d(hl)} {_p(hl / px - 1)}</span>{mid}'
            f'<span>ライン {_d(line)} {_p(line / px - 1)}</span></div>')


def _strike(v: float) -> str:
    return f"${v:,.0f}" if float(v).is_integer() else f"${v:,.2f}"


def _opt_line(r: dict) -> str:
    o = r.get("opt")
    if not o:
        return ""
    cells = []
    for key, label in (("cw", "OP 上値の壁"), ("pw", "OP 下値の支え"), ("gf", "OP 境目")):
        v = o.get(key)
        if v and key == "gf" and v >= 100:
            v = round(v)  # an estimated level, not a listed strike
        value = f'{_strike(v)} <em>{_p(o[key + "p"])}</em>' if v else "—"
        cells.append(f'<div><i>{label}</i><b>{value}</b></div>')
    if all(not o.get(k) for k in ("cw", "pw", "gf")):
        return ""
    low = '<div class="sw-olow">建玉が薄いので参考度低め</div>' if o.get("conf") == "LOW" else ""
    from option_layout import judge
    good = ('<div class="sw-ogood">オプション配置◎ 上に壁なし・損切りより上に支え（Setupsで検証中）</div>'
            if judge(o)[0] else "")
    import fold
    return fold.sub("sw-opt", "OP（参考）", "検証で効果は確認できず",
                    f'<div class="sw-opt">{"".join(cells)}</div>{low}{good}')


def _foot(r: dict) -> str:
    return (f'<div class="sw-ft">値幅 {r["vc"]:.2f}・出来高 {r["vdry"]:.2f}'
            f'・売買代金 {r["dv"]}</div>')


def _wait_reason(r: dict) -> str:
    """Why a fully-qualified name is not at a good entry point yet."""
    line, hl, px, pos = r.get("pivot_line"), r.get("hl"), r["close"], r.get("pos")
    if line is None or (isinstance(line, float) and math.isnan(line)) or not hl or hl >= line:
        return "HL構造なし"
    if px > line:
        up = px / line - 1
        tag = "伸びすぎ" if up > 0.08 else ("ライン抜け後" if up > 0.03 else "ライン抜け直後・だまし注意")
        return f"ライン上{_p(up)}・{tag}"
    if pos is not None and pos > GOOD_POS[1]:
        return f"ライン直下 位置{pos * 100:.0f}%"
    if pos is not None and pos < GOOD_POS[0]:
        return f"HL寄り 位置{pos * 100:.0f}%"
    return ""


def _zone(r: dict) -> str:
    line, hl = r.get("pivot_line"), r.get("hl")
    if line is None or (isinstance(line, float) and math.isnan(line)) or not hl or hl >= line:
        return ""
    z0, z1 = (hl + (line - hl) * f for f in GOOD_POS)
    px = r["close"]
    return f'<span class="sw-c good-o">好位置 {_d(z0)}〜{_d(z1)}（{_p(z0 / px - 1)}〜{_p(z1 / px - 1)}）</span>'


def _health_line(health: dict | None, reg: dict | None) -> str:
    try:
        from breakout_health import positions_line
        return positions_line(health, reg)
    except Exception:
        return ""


def card_html(result: dict) -> str:
    e = html.escape
    core, watch, ep = result["core"], result["watch"], result["ep"]
    late = result.get("late", [])
    reg = result.get("regime")
    stopped = not reg or reg.get("on") is not True or bool(reg.get("guard"))  # unknown regime = stopped (fail closed)
    best = [r for r in core if buyable(r) and not stopped]
    waiting = [r for r in core if not buyable(r) or stopped]
    other_watch = watch
    late_low = [r for r in late if not buyable(r) or stopped]
    late = [r for r in late if buyable(r) and not stopped]
    tile = lambda cls, r, inner: f'<div class="sw-t{cls}" data-tkone="{e(r["ticker"])}">{inner}</div>'
    miss = lambda r: "".join(f'<span class="sw-c need">{e(_need(m, r))}</span>' for m in r["missing"])
    best_body = "".join(
        tile("", r, _top(r, _rs_box(r)) + _chips(r, er=True) + _struct_line(r) + _levels(r) + _opt_line(r) + _foot(r))
        for r in best[:12]
    ) or '<div class="sw-empty">該当なし（週足SARの鮮度と形がそろうのを待つ）。</div>'
    late_body = "".join(
        tile(" late", r, _top(r, _rs_box(r))
             + _chips(r, f'<span class="sw-c">{r["lag"]}日前 {e(r["signal_date"][5:].replace("-", "/"))} '
                         f'{_d(r["signal_close"])}から{_p(r["from_signal"])}</span>', er=True)
             + _struct_line(r) + _levels(r) + _opt_line(r)) for r in late[:10]
    ) or '<div class="sw-empty">該当なし。</div>'
    row = lambda r, extra: (
        f'<div class="sw-w" data-tkone="{e(r["ticker"])}"><span class="sw-tk">{e(r["ticker"])}</span>'
        f'<span class="sw-px">{_d(r["close"])}</span>{_ch(r["chg"])}'
        f'<span class="sw-c">RS189 {r["rs189"]}</span>' + extra + '</div>')
    wait_body = "".join(
        row(r, f'<div class="sw-chips"><span class="sw-c tier t{tier(r)}">優先{tier(r)}</span>'
               + (f'<span class="sw-c old">{e(_wait_reason(r))}</span>' if _wait_reason(r) else "")
               + (f'<span class="sw-c {_sar_label(r)[1]}">{_sar_label(r)[0]}</span>' if _sar_label(r)[0] else "")
               + f'{_er_chip(r)}{_zone(r)}</div>')
        for r in waiting
    ) + "".join(
        row(r, f'<div class="sw-chips"><span class="sw-c tier t{tier(r)}">優先{tier(r)}</span>'
               + f'<span class="sw-c">{r["lag"]}日前に成立・{_p(r["from_signal"])}</span>'
               + (f'<span class="sw-c {_sar_label(r)[1]}">{_sar_label(r)[0]}</span>' if _sar_label(r)[0] else "")
               + _er_chip(r) + '</div>')
        for r in late_low
    )
    def nx_tile(r: dict) -> str:
        n = len(r["missing"])
        pill = f'<span class="sw-c nx{" one" if n == 1 else ""}">あと{n}条件</span>'
        needs = "".join(f'<span class="sw-c need">{e(_need(m, r))}</span>' for m in r["missing"])
        return tile(" nx", r, _top(r, _rs_box(r)) + f'<div class="sw-chips">{pill}{needs}</div>'
                    + _chips(r) + _struct_line(r))
    watch_body = "".join(nx_tile(r) for r in other_watch[:15]) or '<div class="sw-empty">該当なし。</div>'
    shown = ({r["ticker"] for r in best + late + waiting + late_low}
             | {r["ticker"] for r in other_watch[:15]})
    glead = [r for r in result.get("glead", []) if r["ticker"] not in shown]
    glead_near = [r for r in result.get("glead_near", []) if r["ticker"] not in shown]
    gl_all = glead + glead_near
    gl_body = "".join(
        tile(" gl", r, _top(r, _rs_box(r)) + _chips(r) + _struct_line(r) + _levels(r) + _foot(r)) for r in glead[:10]
    ) + "".join(
        tile(" nx", r, _top(r, _rs_box(r)) + '<div class="sw-chips"><span class="sw-c nx one">あと1つ</span>'
             + "".join(f'<span class="sw-c need">{e(_need(m, r))}</span>' for m in r["missing"]) + '</div>' + _chips(r))
        for r in glead_near[:8]
    ) or '<div class="sw-empty">該当なし。</div>'
    if len(glead) > 10 or len(glead_near) > 8:
        gl_body += (f'<div class="sw-hint">表示 {min(len(glead), 10)}+{min(len(glead_near), 8)}件 ／ 全 {len(glead)}+{len(glead_near)}件'
                    '（コピーには全件が入ります）</div>')
    ep_body = "".join(
        tile(" ep", r, _top(r, f'<div class="sw-rs"><b>{r["peer"]}</b><span>テーマ強度</span></div>')
             + '<div class="sw-chips">'
             + f'<span class="sw-c ep">窓 {_p(r["gap"])}</span><span class="sw-c ep">出来高 {r["volx"]:.1f}倍</span>'
             + f'<span class="sw-c">値幅 {r["adr"] * 100:.1f}%</span>'
             + ("" if r["tt"] else '<span class="sw-c miss">トレンドテンプレ外</span>') + '</div>'
             + f'<div class="sw-lv" style="grid-template-columns:repeat(2,minmax(0,1fr))">'
             + f'<div class="stop"><i>損切り −8%</i><b>{_d(r["stop"])}</b></div>'
             + '<div><i>手仕舞い</i><b>60営業日・リスク0.5%</b></div></div>' + _opt_line(r)) for r in ep[:8]
    ) or '<div class="sw-empty">本日のテーマ枠候補なし。</div>'

    def copy_btn(items: list[dict]) -> str:
        tks = ",".join(r["ticker"] for r in items)
        if not tks:
            return ""
        return (f'<button class="cp" data-tk="{e(tks)}" onclick="copyTk(event,this)">コピー '
                f'<span class="n">{len(items)}</span></button>')

    def sec(title: str, note: str, items: list[dict], cls: str = "") -> str:
        return (f'<div class="sw-sec{cls}"><span>{title}<small>{note}</small></span>{copy_btn(items)}</div>')

    wait_block = (
        '<details class="sw-fold"><summary>'
        f'<span>条件OKだが買わない<small>週足SARベア・HL寄り・決算が近い{"・地合い停止" if stopped else ""}</small></span><b>{len(waiting) + len(late_low)}</b></summary>'
        '<div class="sw-hint">全条件は満たす（または1〜2日前に満たした）が、週足SARがベア、またはHL→ラインの0〜50%（HL寄り）。'
        '検証（個別株だけ・翌営業日の寄りで売買）ではこれを外すと年率24.8%→28.7%、最大DD−32.8%→−30.7%。週足SARがブルに戻るか、ラインに寄れば本命へ。'
        f'決算まで{ER_DAYS}日以内の銘柄も買わない（12月28日の判定から）。決算のあとも条件がそろっていれば本命に戻る。</div>'
        f'{wait_body}</details>' if waiting or late_low else "")
    summary = "".join(f'<span class="{c}">{k}<b>{n}</b></span>' for k, n, c in
                      (("本命", len(best), "on" if best else ""),
                       ("まだ入れる", len(late), ""), ("次の候補", len(other_watch), ""),
                       ("好位置", len(glead) + len(glead_near), ""),
                       ("テーマ", len(ep), ""), ("買わない", len(waiting) + len(late_low), "")))
    return (
        f'<div class="card" id="{CARD_ID}" data-source-improvement="swing-screener" data-rule="{RULE_ID}"'
        f' data-session="{e(result["session"])}" data-regime="{"unknown" if not reg else ("on" if reg.get("on") else "off")}"'
        f' data-guard="{"on" if reg and reg.get("guard") else "off"}"'
        + (f' data-size="{entry_weight(result["session"], (reg or {}).get("dist")):.6f}">' if result["session"] >= SIZE_FROM else '>') +
        '<div class="chd"><h2>スイング候補（新ルール）<span class="h2en">Swing Screener</span></h2>'
        f'<div class="chd-now" style="color:#23824d"><b>{len(best)}</b><span>本命</span></div></div>'
        f'<div class="sub">{e(result["session"])} 終値基準・流動性あり{result["universe"]}銘柄から選定'
        f'{result.get("selected", 0)}銘柄。タップで銘柄詳細。</div>'
        f'<div class="sw-sum">{summary}</div>' + _regime_bar(reg) + _size_bar(reg, result["session"]) + _health_line(result.get("health"), reg)
        + sec("本命", "全条件OK×週足SARブル×HL寄り以外×決算が近くない・翌営業日の寄りで買い", best) + best_body
        + sec("まだ入れる", "1〜2日前に成立・本命と同じ条件", late) + late_body
        + sec("次の候補", "選定OK・あと少しで成立", other_watch[:15])
        + '<div class="sw-hint">並び順：優先S・A×あと1条件 → 優先B×あと1条件 → 優先S・A×あと2条件 → その他。'
          '10営業日以内に条件がそろう率と、そろった後の成績で決めた順。'
          '<b>ステージ2の後期（22週以上）は、条件が1つでも足りないうちは買わない</b>（赤い印）。</div>'
        + watch_body
        + sec("好位置リーダー（検討可）", f"本命の外・監視のみ（形OK {len(glead)}・あと1つ {len(glead_near)}）", gl_all)
        + '<div class="sw-hint">本命の一歩外（売買代金上位50%・RS189とRS63が上位20%・TT）で、週足SAR転換8週以内の好位置にあり、形がそろった銘柄。'
          '2015〜2026年の過去検証でPF 2.12・年19件（本命と重なるものを除く）。本命の枠に機械的に混ぜると、10月12日までの設定では年率53.4%→53.6%だが、2021〜26年は77.9%→67.9%、個別株だけ28.7%→27.7%、余剰資金をQQQ 39.0%→36.9%と、ほかの設定ではすべて下がる（2022年の負けは−12.3%→−6.5%と浅くなるが最大DDは同じ）。上乗せが不安定なため、'
          f'空き枠があるときに裁量で検討する監視リスト。入るなら本命と同じ売買ルールで通常スイングの{MAX_NAMES}枠に含める'
          + ('（地合い停止中は新規不可・参考表示）' if stopped else '') + '。</div>'
        + gl_body
        + sec("テーマ枠", "本日の窓開け", ep) + ep_body
        + wait_block
        + '<details class="cxpl" style="margin-top:10px"><summary>ルールと見方</summary><div class="cxpl-b">'
        '<b>選定</b>：トレンドテンプレート（株価＞50日線＞150日線＞200日線・200日線が20日前より上・52週高値から−25%以内）・'
        '50日平均売買代金が上位5%・189日リターンが上位10%（株価$10以上・売買代金$20M以上の銘柄内）。<br/>'
        '<b>形</b>：10日/50日の平均値幅0.9以下・5日/50日の出来高0.9以下・当日+3%未満・前日+3%以下。本命は引けの後に出るので翌営業日の寄りで買う。<br/>'
        '<b>UD比</b>（2026年11月24日から）：50日の上昇日の平均出来高÷下落日の平均出来高が1.4以上なら本命にしない（次の候補に残す）。'
        '上がる日に出来高が集まりすぎた銘柄は、この後の伸びが小さかった（2014〜26年の本命で13年中11年）。<br/>'
        '<b>地合い</b>：QQQが200日線より上の日だけ新規で買う（割れている日は本命を出さない。持ち株は通常の手仕舞いルール）。'
        '個別株だけの検証（2015年1月〜2026年8月・翌営業日の寄りで売買）で年率26.1%→28.7%、2022年の損失−16.2%→−8.9%。100〜300日線のどれでもほぼ同じ（旧計算）。'
        'MC57（≥40〜60）や日足SAR・21EMAで止めると、戻りの初動を逃して年率が下がる。週足SARはほぼ影響なし。<br/>'
        '<b>本命</b>：全条件OK×週足SARがブル×HL寄り（HL→ラインの0〜50%）以外。'
        '個別株だけの検証（2015年1月〜2026年8月・翌営業日の寄りで売買・6銘柄×1/6・株の上限なし）で年率28.7%・最大DD−30.7%（全条件OKを全部買うと24.8%・−32.8%）。'
        '好位置・ライン直下・ライン上（伸びすぎ含む）は外すと悪化するので位置では絞らない。<br/>'
        f'<b>決算</b>（2026年12月28日の判定から）：決算まで{ER_DAYS}日以内なら本命にせず「条件OKだが買わない」に置く。日数は営業日で、株価が決算に反応する日まで（引け後の発表なら翌日）。'
        '日付はTradingView、未確定ならYahoo Financeとも比べて早い方。わからない時は「不明」と出すので、買う前に確認する。買い増しと売りは変えない。<br/>'
        '<b>ステージ2の時期</b>（表示だけ）：初期は1〜7週、中期は8〜21週、後期は22週以上。本命なら後期でも買う。後期で条件が足りないものは買わない（数字はRulesタブの3）。<br/>'
        '<b>優先度</b>（並び順とバッジだけ）：S 好位置×週足SAR転換0〜5週／A SAR 2〜5週（旬）／B SAR転換週・1週目・6〜8週／'
        'C SAR9週〜／D SARベア・HL構造なし。SARの鮮度や好位置で絞ると勝率は上がるが件数が減って年率は下がる（個別株だけでS・Aだけにすると年率16.5%）。'
        '週足SARは0.02・0.02・0.08、確定した週足のみ。<br/>'
        '<b>次の候補の並び</b>：監視した日から10営業日以内に全条件がそろう率×そろった後の成績で、'
        '優先S・A×あと1条件 → B×あと1 → S・A×あと2 → その他。残り条件数は「あと1かどうか」だけが効く。<br/>'
        f'<b>売買</b>：通常スイング最大{MAX_NAMES}銘柄・個別株の合計は総資産の{STOCK_CAP_NOW_LABEL}まで（12月28日の判定から。それまでは{STOCK_CAP_LABEL}）。最初は総資産の{SIZE_LABEL}を買い（12月28日の判定から。それまでは1/6）、−8%で損切り（初回のリスクは総資産の{WEIGHT_NEAR_HIGH * STOP:.1%}〜{CORE_RISK:.1%}、窓開け・スリッページを除く）。'
        '終値が買値+10%に届いた日に値幅が縮んでいれば（10日÷50日が0.9以下）翌営業日の寄りで同額、+20%でも同じ条件でもう一度同額を買い増し（1銘柄の上限は資金の40%。2026年12月28日の終値から）。安値21EMAを割って引けたら翌営業日の寄りで手仕舞い。'
        '<b>利益保護</b>：終値が買ってからの最高値の−15%を下回ったら翌営業日の寄りで手仕舞い。'
        '<b>守りモード</b>は2026-10-29で廃止（条件を動かすと効果が五分五分だったため）。'
        f'余剰資金：ブレイク成功度が不調（マイナスで不調、+1.5%を超えるまで続く）なら{SLEEVE_WEAK}%をTQQQルール枠（Rulesタブ9。QQQが52週高値から3%以内の日は{SLEEVE_NEAR_HIGH}%）、好調なら{SLEEVE_NORMAL}%（現金のまま）。大底フル中は{SLEEVE_WEAK}%。'
        f'{BT_PERIOD}の検証（翌営業日の寄りで売買・今のルール）で年率{BT["cagr"]}%・最大DD{str(BT["dd"]).replace("-", "−")}%（最大DDは{RECHECK_SHORT}。個別株だけなら{BT["stock_cagr"]}%、余剰資金をQQQにすると{BT["qqq_cagr"]}%）。<br/>'
        '<b>外した条件</b>：52週安値+30%・10日線+12%以内・高値+25%で建値へ。前の2つを足しても成績はほぼ同じ（個別株だけ28.7%→29.5%）。建値へ動かすルールは効果なし（旧計算）。<br/>'
        '<b>バー</b>：緑の始まりがHL（切り上げた安値・割れたら構造崩れ）、緑の終わりがピボットライン'
        '（直近のLL→HL間の最高値・期間2〜10本で一番狭い構造）、黒い線が今の株価。濃い緑がHL→ラインの50〜75%（好位置）。<br/>'
        '<b>下段の数字</b>：値幅＝10日÷50日の平均値幅、出来高＝5日÷50日の平均出来高（静かな日が続くと下がる）、'
        '売買代金＝流動性の順位（100が最大）。RS21・63は参考表示。<br/>'
        '<b>OP（オプション・参考）</b>：Yahoo Financeのオプションデータ（2026年11月18日まではCboeの遅延データ）。45日以内に満期のオプションで、建玉×ガンマが最大の行使価格を'
        '上値の壁（コール）と下値の支え（プット）、ディーラーのガンマが正負に入れ替わる価格を境目として表示。建玉は前営業日時点。判定には使わない。<br/>'
        '<b>まだ入れる</b>：1〜2日前に条件が成立し、成立時の終値+3%以内・その後に損切り/安値21EMA割れなし・'
        '選定条件を維持・当日+3%未満。損切りは今の価格から−8%。<br/>'
        '<b>テーマ枠</b>：窓+5〜20%・終値+5%以上・出来高3〜15倍・上半分引け・50日線上・値幅3〜7%・'
        f'相関の高い15銘柄のRS平均（テーマ強度）50〜90。リスク0.5%・別枠で同時3銘柄（通常スイングとの合計最大{MAX_NAMES + 3}）・60営業日で手仕舞い。<br/>'
        '現存銘柄のみ・税金なしの検証で、上場廃止銘柄は未検証。売買指示ではない。'
        '</div></details>'
        '</div>'
    )


LAST: dict | None = None  # the last evaluated result (same process only)


def apply(text: str, frame: pd.DataFrame, walls_fn=None, regime: dict | None = None,
          health: dict | None = None, earn_fn=None) -> str:
    """Insert the card; ``walls_fn(targets, session)`` optionally adds option walls,
    ``earn_fn(tickers, session, buys)`` the next earnings dates (earnings_gate.fetch)."""
    if f'id="{CARD_ID}"' in text or SECTION not in text:
        return text
    try:
        result = evaluate(frame)
    except Exception as exc:  # display-only: never break publication
        print(f"swing screener skipped: {exc!r}", flush=True)
        return text
    result["regime"] = regime
    result["health"] = health
    try:  # ステージ2の初期・中期・後期 on the tiles (display only; no rule reads it)
        add_stage([r for k in ("core", "late", "watch", "glead", "glead_near") for r in result.get(k) or []], frame)
    except Exception as exc:
        print(f"stage chips skipped: {exc!r}", flush=True)
    if earn_fn is not None:  # 決算が近い銘柄は本命にしない (before the card and every reader of LAST)
        try:
            import earnings_gate
            groups = [r for k in ("core", "late", "watch", "glead", "glead_near") for r in result.get(k) or []]
            buys = {r["ticker"] for k in ("core", "late") for r in result.get(k) or []}
            dates = earn_fn([r["ticker"] for r in groups], result["session"], buys) or {}
            earnings_gate.mark(groups, dates, result["session"])
        except Exception as exc:
            print(f"earnings gate skipped: {exc!r}", flush=True)
    found: dict = {}
    if walls_fn is not None:
        seen_t: set = set()
        rows = [r for r in result["core"] + result.get("late", []) + result["ep"]
                + [w for w in result["watch"] if _good(w)] + result["watch"][:15]
                + result.get("glead", [])[:10] + result.get("glead_near", [])[:8]
                if not (r["ticker"] in seen_t or seen_t.add(r["ticker"]))]
        targets = {r["ticker"]: r["close"] for r in rows}
        group = {t: "cand" for t in targets}
        # Candidates first (they are displayed); then the study groups, stored only
        # in the ticker detail (DET) with a group tag for the weekly option-wall
        # study.  Not displayed on the card.
        for t, px, grp in result.get("study", []):
            if t not in targets:
                targets[t] = px
                group[t] = grp
        try:
            found = walls_fn(targets, result["session"]) or {}
            for t, opt in found.items():
                if isinstance(opt, dict):
                    opt["grp"] = group.get(t, "cand")
        except Exception as exc:
            print(f"option walls skipped: {exc!r}", flush=True)
        for r in rows:
            r["opt"] = found.get(r["ticker"])
    try:
        card = card_html(result)
    except Exception as exc:
        print(f"swing screener skipped: {exc!r}", flush=True)
        return text
    text = text.replace(SECTION, SECTION + card, 1)
    text = text.replace("</head>", STYLE + "</head>", 1)
    global LAST
    LAST = result  # read by option_layout (Setups) in the same run
    if found:
        from options_walls import update_det
        text = update_det(text, found)
    if 'data-fold="sw-opt"' in card:
        import fold
        text = fold.ensure(text)
    return text
