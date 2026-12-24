"""指数・レバの色: the index mode of the TradingView indicator "Trend Color v3" for QQQ, SOXX, SPY and IWM (display only).

1 青 up / 4 緑 up side, waiting / 2 黄 down side, waiting / 3 赤 down.  濃い = same way as the 200-day line, 薄い = against it
(濃い赤: the long trend is down too; 薄い赤: a pullback inside a long up-trend).  TQQQ is read on QQQ, SOXL on SOXX.
The side flips only when the close is beyond both the parabolic SAR and the 21-day EMA +- 0.5 ATR; the long trend only when it
is 1 ATR beyond the 200-day average.  Not an order: TQQQ is traded by tqqq_rule.py.

Prices are dividend adjusted, as in the swing rules' QQQ gate and in the indicator.  The refresh keeps 260 sessions, too few for
a 200-day trend with memory, so seed/index-color-bars.json keeps 700 and each refresh rescales them to the newest adjustment
(a dividend or a split multiplies all earlier prices by one factor) before appending the new sessions.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

SEED = "seed/index-color-bars.json"
SYMBOLS = (("QQQ", "TQQQ"), ("SOXX", "SOXL"), ("SPY", ""), ("IWM", ""))
KEEP, DAYS = 700, 252
BUF, LONG_BUF, WAIT, RSI_UP, RSI_DN, SPIKE = 0.5, 1.0, 2, 52.0, 47.0, 3.0


def sar(h: list[float], l: list[float], c: list[float], start=0.02, inc=0.02, top=0.08) -> list[float | None]:
    """Pine's ta.sar."""
    out: list[float | None] = [None] * len(c)
    up, ep, af, res = False, 0.0, start, 0.0
    for i in range(1, len(c)):
        first = i == 1
        if first:
            up = c[1] > c[0]
            ep, res, af = (h[1], l[0], start) if up else (l[1], h[0], start)
        res += af * (ep - res)
        if up and res > l[i]:
            first, up, res, ep, af = True, False, max(h[i], ep), l[i], start
        elif not up and res < h[i]:
            first, up, res, ep, af = True, True, min(l[i], ep), h[i], start
        if not first:
            if up and h[i] > ep:
                ep, af = h[i], min(af + inc, top)
            elif not up and l[i] < ep:
                ep, af = l[i], min(af + inc, top)
        for k in (1, 2):
            if i >= k:
                res = min(res, l[i - k]) if up else max(res, h[i - k])
        out[i] = res
    return out


def smooth(x: list[float | None], n: int, a: float) -> list[float | None]:
    """Pine's ta.ema (a = 2/(n+1)) and ta.rma (a = 1/n): seeded with the simple average."""
    out: list[float | None] = [None] * len(x)
    s = next((i for i, v in enumerate(x) if v is not None), len(x))
    if s + n > len(x):
        return out
    out[s + n - 1] = sum(x[s:s + n]) / n
    for i in range(s + n, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def colors(h: list[float], l: list[float], c: list[float]) -> list[tuple[int, bool] | None]:
    """(colour, 濃い) per session."""
    n = len(c)
    s = sar(h, l, c)
    e = smooth(c, 21, 2 / 22)
    tr = [h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, n)]
    a = smooth(tr, 14, 1 / 14)
    u = smooth([None] + [max(c[i] - c[i - 1], 0.0) for i in range(1, n)], 14, 1 / 14)
    d = smooth([None] + [max(c[i - 1] - c[i], 0.0) for i in range(1, n)], 14, 1 / 14)
    r = [None if x is None else 100.0 if y == 0 else 100 - 100 / (1 + x / y) for x, y in zip(u, d)]
    out: list[tuple[int, bool] | None] = []
    side, since, x, up = 1, 0, 4, True
    for i in range(n):
        if s[i] is None or e[i] is None or a[i] is None or r[i] is None:
            out.append(None)
            continue
        was, dr = side, (r[i] - r[i - 1]) if r[i - 1] is not None else math.nan
        if side == 1 and c[i] < s[i] and c[i] < e[i] - BUF * a[i]:
            side = -1
        elif side == -1 and c[i] > s[i] and c[i] > e[i] + BUF * a[i]:
            side = 1
        if side != was:
            x, since = (4 if side == 1 else 2), 0
        else:
            since += 1
        if side == 1:
            if x == 4 and r[i] > RSI_UP and c[i] > e[i] and since >= WAIT and dr <= SPIKE:
                x = 1
            elif x == 1 and c[i] < e[i] - BUF * a[i]:
                x = 4
        elif x == 2 and r[i] < RSI_DN and c[i] < e[i] and since >= WAIT and dr >= -SPIKE:
            x = 3
        elif x == 3 and c[i] > e[i] + BUF * a[i]:
            x = 2
        if i >= 199:
            m = sum(c[i - 199:i + 1]) / 200
            if up and c[i] < m - LONG_BUF * a[i]:
                up = False
            elif not up and c[i] > m + LONG_BUF * a[i]:
                up = True
        out.append((x, (side == 1) == up) if i >= 199 else (x, True))
    return out


def load(root: Path) -> dict:
    try:
        return json.loads((root / SEED).read_text(encoding="utf-8")).get("bars") or {}
    except (OSError, ValueError):
        return {}


def extend(bars: list[list], rows: list[dict], session: str) -> list[list]:
    """Append the refresh's sessions after the stored ones; the session itself is replaced on a rerun."""
    new = [[str(r["date"])[:10], *(round(float(r[k]), 6) for k in ("high", "low", "close"))] for r in rows
           if r.get("close") is not None and r.get("high") is not None and r.get("low") is not None and str(r["date"])[:10] <= session]
    bars = [b for b in bars if b[0] < session]
    if not bars or not new:
        return bars
    same = {b[0]: b[3] for b in new}.get(bars[-1][0])
    if same and same != bars[-1][3]:                        # a dividend or a split since the last refresh
        k = same / bars[-1][3]
        bars = [[b[0], *(round(v * k, 6) for v in b[1:])] for b in bars]
    if same is None and new[0][0] > bars[-1][0]:            # a hole between the stored and the new sessions
        return []
    return (bars + [b for b in new if b[0] > bars[-1][0]])[-KEEP:]


def compute(root: Path, session: str, market: dict | None = None) -> list[dict]:
    """One row per index whose bars reach ``session``; the extended bars are stored for the next refresh."""
    store, out = load(root), []
    series = (market or {}).get("series") or {}
    for sym, lev in SYMBOLS:
        stored = store.get(sym) or []
        b = extend(stored, series.get(sym) or [], session) if series.get(sym) else stored
        if (len(b) < 260 or b[-1][0] != session) and len(stored) >= 260 and stored[-1][0] == session:
            # A later run for the same session whose inputs lack its bar (SOXX and IWM are diagnostic
            # market inputs, so Yahoo may miss their current bar without failing the refresh) keeps the
            # bars an earlier run already stored for this session instead of dropping the row.
            b = stored
        if len(b) < 260 or b[-1][0] != session:
            # Surfaced as a workflow annotation so a missing row is noticed, not silently dropped.
            print(f"::warning::指数・レバの色: {sym} has no bar for {session}; row not shown", flush=True)
            continue
        store[sym] = b
        c = [x[3] for x in b]
        col = colors([x[1] for x in b], [x[2] for x in b], c)
        now, k = col[-1], 0
        while k < len(col) and col[-1 - k] == now:
            k += 1
        # two characters per session: colour and 1 (濃い) / 0 (薄い)
        out.append({"s": sym, "lev": lev, "c": now[0], "d": now[1], "n": k, "gap": round((c[-1] / (sum(c[-200:]) / 200) - 1) * 100, 1),
                    "h": "".join(f"{x[0]}{int(x[1])}" for x in col[-DAYS:])})
    if out and series:
        (root / SEED).write_text(json.dumps({"note": "high, low, close, dividend adjusted", "bars": store}, separators=(",", ":")), encoding="utf-8")
    return out
