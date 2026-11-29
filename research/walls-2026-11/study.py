"""Do the walls hold? Volume nodes, anchored VWAPs and option walls on Positions-type stocks (local research).

Stocks: the swing screener's selection (trend template, dollar volume top 5%, RS189 top 10%; the pool that the
Positions tab's 本命 / 次の候補 come from), 2025-11-03 .. 2026-10-30, one look per stock every 10+ sessions.
Levels on the look day (data up to that close only):
  volume node : 120-session volume-by-price (volume spread evenly over each day's range, 60 bins, smoothed);
                nearest local peak >= 1.2x the average bin above / below the close
  POC         : the biggest bin
  AVWAP high  : anchored VWAP from the 52-week high day
  AVWAP low   : anchored VWAP from the 60-session low day
  AVWAP earn  : anchored VWAP from the last earnings day (SEC 8-K item 2.02) in the last 120 sessions
  option walls: call wall / put wall / gamma flip stored by the site (track-record/option-layout.json, Oct-Nov 2026)
A level above the close is tested as resistance, below as support; only levels 1-20% away.
Test (rules fixed before looking): first touch within 20 sessions (10 for option walls; resistance = high >= level,
support = low <= level); "held" = no close beyond the level by 1% in that session and the next 5.
Placebo: the same stock's path with a level at a distance drawn from other looks' real distances (same kind,
same side). A wall works if it holds more often than its placebo.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
WORK = Path("/home/claude/narr-work")
sys.path.insert(0, str(ROOT / "scripts"))
from swing_screener import DV_PCT, MIN_DV, MIN_PRICE, RS189_PCT  # noqa: E402

rng = np.random.default_rng(7)
px = pd.read_parquet(WORK / "ohlc2y.parquet")
O, H, L, C, V = (px[k] for k in ("Open", "High", "Low", "Close", "Volume"))
tick = [t for t in C.columns if t not in ("SPY", "QQQ")]
O, H, L, C, V = (x[tick] for x in (O, H, L, C, V))
dates = C.index
ma50, ma150, ma200 = (C.rolling(n).mean() for n in (50, 150, 200))
hi252 = H.rolling(252, min_periods=200).max()
dv50 = (C * V).rolling(50, min_periods=40).mean()
liquid = (C >= MIN_PRICE) & (dv50 >= MIN_DV)
tt = (C > ma50) & (ma50 > ma150) & (ma150 > ma200) & (ma200 > ma200.shift(20)) & (C >= 0.75 * hi252)
dvp = dv50.where(liquid).rank(axis=1, pct=True) * 100
rsp = (C / C.shift(189) - 1).where(liquid).rank(axis=1, pct=True) * 100
sel = (liquid & tt & (dvp >= DV_PCT) & (rsp >= RS189_PCT)).loc["2025-11-03":"2026-10-30"]
print("selection stock-days", int(sel.to_numpy().sum()), "stocks", int(sel.any().sum()))

# earnings sessions from SEC 8-K item 2.02
filings = json.loads((WORK / "eightk.json").read_text())
earn = {}
for t, recs in filings.items():
    ds = []
    for acc, items, form in recs:
        if "2.02" not in (items or ""):
            continue
        ts = pd.Timestamp(acc, tz="UTC").tz_convert("America/New_York")
        d = ts.tz_localize(None).normalize()
        if ts.hour * 60 + ts.minute >= 16 * 60:
            d += pd.Timedelta(days=1)
        i = dates.searchsorted(d)
        if i < len(dates):
            ds.append(i)
    earn[t] = sorted(set(ds))

Hn, Ln, Cn, Vn = (x.to_numpy(float) for x in (H, L, C, V))
col = {t: j for j, t in enumerate(tick)}


def avwap(j, a, i):
    tp = (Hn[a:i + 1, j] + Ln[a:i + 1, j] + Cn[a:i + 1, j]) / 3
    v = Vn[a:i + 1, j]
    m = np.isfinite(tp) & np.isfinite(v)
    return float((tp[m] * v[m]).sum() / v[m].sum()) if v[m].sum() > 0 else np.nan


def profile_levels(j, i, n=120, bins=60):
    h, l, v = Hn[i - n + 1:i + 1, j], Ln[i - n + 1:i + 1, j], Vn[i - n + 1:i + 1, j]
    m = np.isfinite(h) & np.isfinite(l) & np.isfinite(v)
    h, l, v = h[m], l[m], v[m]
    if len(h) < 80:
        return None
    lo, hi = l.min(), h.max()
    edges = np.linspace(lo, hi, bins + 1)
    prof = np.zeros(bins)
    for a, b, vv in zip(l, h, v):
        i0, i1 = np.searchsorted(edges, a, "right") - 1, np.searchsorted(edges, b, "left")
        i0, i1 = max(i0, 0), min(max(i1, i0 + 1), bins)
        prof[i0:i1] += vv / (i1 - i0)
    sm = np.convolve(prof, np.ones(3) / 3, mode="same")
    mid = (edges[:-1] + edges[1:]) / 2
    peaks = [k for k in range(1, bins - 1) if sm[k] >= sm[k - 1] and sm[k] >= sm[k + 1] and sm[k] >= 1.2 * sm.mean()]
    return mid, peaks, int(np.argmax(sm))


looks = []
for t in tick:
    if t not in sel.columns:
        continue
    s = sel[t].to_numpy()
    last = -99
    for k in np.where(s)[0]:
        i = dates.get_loc(sel.index[k])
        if i - last >= 10:
            looks.append((t, i))
            last = i
print("looks", len(looks))

levels = []
for t, i in looks:
    j = col[t]
    c = Cn[i, j]
    add = lambda kind, lv: levels.append({"t": t, "i": i, "kind": kind, "level": lv, "close": c})
    pl = profile_levels(j, i)
    if pl:
        mid, peaks, poc = pl
        up = [mid[k] for k in peaks if mid[k] > c * 1.01]
        dn = [mid[k] for k in peaks if mid[k] < c * 0.99]
        if up:
            add("出来高の山", min(up))
        if dn:
            add("出来高の山", max(dn))
        add("POC", mid[poc])
    a = int(np.nanargmax(Hn[i - 251:i + 1, j])) + i - 251
    if i - a >= 5:
        add("AVWAP高値起点", avwap(j, a, i))
    a = int(np.nanargmin(Ln[i - 59:i + 1, j])) + i - 59
    if i - a >= 5:
        add("AVWAP安値起点", avwap(j, a, i))
    e = [x for x in earn.get(t, []) if i - 120 <= x <= i - 3]
    if e:
        add("AVWAP決算起点", avwap(j, e[-1], i))

# option walls from the site's own record
ol = json.loads((ROOT / "track-record/option-layout.json").read_text())["days"]
for d, v in ol.items():
    i = dates.searchsorted(pd.Timestamp(d))
    if i >= len(dates) or dates[i] != pd.Timestamp(d):
        continue
    for r in v["rows"]:
        t = r["t"]
        if t not in col:
            continue
        c = Cn[i, col[t]]
        for key, kind in (("cw", "OP上値の壁"), ("pw", "OP下値の支え"), ("gf", "OPガンマ境目")):
            if r.get(key):
                levels.append({"t": t, "i": i, "kind": kind, "level": float(r[key]), "close": c, "op": True})

lv = pd.DataFrame(levels)
lv["dist"] = lv["level"] / lv["close"] - 1
lv["side"] = np.where(lv["dist"] > 0, "上値", "下値")
lv = lv[(lv["dist"].abs() >= 0.01) & (lv["dist"].abs() <= 0.20) & np.isfinite(lv["level"])].copy()
lv["op"] = lv["op"].fillna(False)
print("levels", len(lv), lv.groupby(["kind", "side"]).size().to_dict())


def test(t, i, level, side, horizon):
    j = col[t]
    end = min(i + horizon, len(dates) - 1)
    if end <= i:
        return None, None
    for k in range(i + 1, end + 1):
        touched = Hn[k, j] >= level if side == "上値" else Ln[k, j] <= level
        if touched:
            w = Cn[k:min(k + 6, len(dates)), j]
            if len(w) < 6:
                return None, None
            broke = (w > level * 1.01).any() if side == "上値" else (w < level * 0.99).any()
            return True, not broke
    return False, None


out = []
for r in lv.itertuples():
    hz = 10 if r.op else 20
    if r.i + hz + 5 >= len(dates):
        continue
    pool = lv[(lv.kind == r.kind) & (lv.side == r.side) & (lv.t != r.t)]["dist"].to_numpy()
    tch, held = test(r.t, r.i, r.level, r.side, hz)
    ptch, pheld = (None, None)
    if len(pool):
        pd_ = float(rng.choice(pool))
        ptch, pheld = test(r.t, r.i, r.close * (1 + pd_), r.side, hz)
    out.append({"kind": r.kind, "side": r.side, "dist": r.dist, "touch": tch, "held": held,
                "p_touch": ptch, "p_held": pheld, "half": "前半" if dates[r.i] < pd.Timestamp("2026-05-01") else "後半"})
res = pd.DataFrame(out)


def summ(g):
    a = g[g.touch == True]  # noqa: E712
    b = g[g.p_touch == True]  # noqa: E712
    ha, hb = a["held"].mean(), b["p_held"].mean()
    se = np.sqrt(ha * (1 - ha) / max(len(a), 1) + hb * (1 - hb) / max(len(b), 1))
    return pd.Series({"levels": len(g), "touched": len(a), "held_wall": ha, "held_placebo": hb,
                      "diff": ha - hb, "diff_2se": 2 * se})


pd.set_option("display.width", 200)
tab = res.groupby(["kind", "side"]).apply(summ)
print("\n== held rate after the first touch: wall vs placebo\n", tab.round(3))
tab_h = res[~res.kind.str.startswith("OP")].groupby(["kind", "side", "half"]).apply(summ)
print("\n== by half (Nov-Apr / May-Oct)\n", tab_h[["touched", "held_wall", "held_placebo", "diff"]].round(3))
(HERE / "results.json").write_text(json.dumps({
    "looks": len(looks), "levels": int(len(res)),
    "by_kind": {f"{k[0]}|{k[1]}": {c: (None if pd.isna(v) else round(float(v), 4)) for c, v in row.items()} for k, row in tab.iterrows()},
    "by_half": {f"{k[0]}|{k[1]}|{k[2]}": {c: (None if pd.isna(v) else round(float(v), 4)) for c, v in row.items()} for k, row in tab_h.iterrows()},
}, ensure_ascii=False, indent=1))
