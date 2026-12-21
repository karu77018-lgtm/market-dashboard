"""底値チェック (display + ledger only), shown in the top card's 底のサイン panel (top_panel.py).

Never changes an order, MC57, V38, Massive, FRED or publication logic.  Three rows, read top-down:

1. 値動き (the only row that decides): QQQ's latest follow-through day by the FTD card's own rules
   (ftd_check.events) and whether it broke (a close under the FTD-day low).
2. パニック: the VIX score of the MRI (limelightle-debug.github.io/mri-app, the VIX level against the
   last 10 years, 0-100, low = fear).  Its bottom-5% zone was reached at 7 of the 10 large QQQ lows
   of 2010-2026 (not 2010-07, 2016-02, 2023-10), but often early.
3. 大底の種類: the MRI itself (with its CAPE and SKEW scores shown).  The MRI only reaches its bottom-5%
   zone in bear-market lows (2020, 2022, 2025), not in corrections (2015, 2016, 2018).

Replay of this card, 2010-02 .. 2026-11 (first day of each verdict, entry at the next open, QQQ):
大底候補＋FTD 8 times, one year later +38% on average and all eight up, further fall after entry
-8% on average (worst -18%); 調整の底候補＋FTD 11 times, +16% on average, 8 of 11 up, further fall
-10% (worst -24%, early 2022).  The VIX zone alone: worst further fall -29%.  Adding these to the
TQQQ rule did no better than a price-only condition (QQQ -25% + FTD) and worsened the 2018-
drawdown, so it is display only.
Valuation (forward P/E, CAPE level) is not used for timing: estimates lag price.

The MRI rows are fetched from the MRI site at refresh time; when that fails the last recorded
readings stay on the card with their date.
"""
from __future__ import annotations

import json
import math
import os
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LEDGER = Path("track-record/bottom-check.json")
SCHEMA = "bottom-check.1"
MRI_URL = "https://limelightle-debug.github.io/mri-app/data/mri.json"
WINDOW = 20          # a zone reading stays armed, and an FTD stays fresh, for this many sessions
# bottom-5% lines of the MRI scores, 2010-02-11 .. 2026-11-25 (0-1 scale)
TH = {"vix": 0.036, "skew": 0.034, "cape": 0.073, "mri": 0.148}
KEEP = 60            # sessions kept in the ledger


# ---------------------------------------------------------------- inputs

def mri_frame(obj: dict) -> pd.DataFrame | None:
    """Daily MRI rows [date, vix, skew, cape, vixRisk, skewRisk, capeRisk, mri, ...] -> 0-1 scores."""
    rows = (obj or {}).get("daily") or []
    out = []
    for r in rows:
        try:
            out.append((pd.Timestamp(str(int(r[0]))), float(r[4]), float(r[5]), float(r[6]), float(r[7])))
        except (TypeError, ValueError, IndexError):
            continue
    if not out:
        return None
    f = pd.DataFrame(out, columns=["date", "vix", "skew", "cape", "mri"]).set_index("date").sort_index()
    return f[~f.index.duplicated(keep="last")]


def fetch_mri(url: str = MRI_URL, timeout: int = 20) -> pd.DataFrame | None:
    req = urllib.request.Request(url, headers={"User-Agent": "market-dashboard"})
    with urllib.request.urlopen(req, timeout=timeout) as h:
        return mri_frame(json.loads(h.read().decode("utf-8")))


def qqq_frame(market: dict) -> pd.DataFrame | None:
    import ftd_check
    return ftd_check._frame(market, "QQQ")


# ---------------------------------------------------------------- state

def states(q: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    """Per QQQ session: the readings, the armed zones, the fresh FTD and the verdict."""
    import ftd_check
    idx = q.index
    s = m.reindex(idx.union(m.index)).ffill().reindex(idx)        # last MRI row known at each close
    mday = pd.Series(m.index, index=m.index).reindex(idx.union(m.index)).ffill().reindex(idx)
    zone = {k: (s[k] <= TH[k]).fillna(False) for k in TH}
    armed = {k: z.astype(int).rolling(WINDOW, min_periods=1).max().astype(bool) for k, z in zone.items()}
    low = {k: s[k].rolling(WINDOW, min_periods=1).min() for k in TH}
    d52 = q["close"] / q["close"].rolling(252, min_periods=1).max() - 1
    n = len(idx)
    ftd_i = np.full(n, -1)
    ftd_end = np.full(n, -1)
    for e in ftd_check.events(q):
        i, end = e["i"], e["end"] if e["end"] is not None else n
        for j in range(i, min(n, i + WINDOW)):
            ftd_i[j], ftd_end[j] = i, end
    rows = []
    for j, d in enumerate(idx):
        i = int(ftd_i[j])
        ftd = None
        if i >= 0:
            broken = ftd_end[j] <= j
            ftd = {"date": str(idx[i].date()), "age": j - i, "broken": bool(broken),
                   "low": float(q["low"].iloc[i])}
        fresh = ftd is not None and not ftd["broken"]
        big_at_ftd = fresh and bool(armed["mri"].iloc[i])
        vix_at_ftd = fresh and bool(armed["vix"].iloc[i])
        if big_at_ftd:
            verdict = "big_ftd"
        elif vix_at_ftd:
            verdict = "vix_ftd"
        elif bool(armed["mri"].iloc[j]) or bool(armed["vix"].iloc[j]):
            verdict = "wait"
        else:
            verdict = "none"
        rows.append({"day": str(d.date()), "d52": d52.iloc[j], "mri_day": None if pd.isna(mday.iloc[j]) else str(pd.Timestamp(mday.iloc[j]).date()),
                     **{k: s[k].iloc[j] for k in TH}, **{f"{k}_low": low[k].iloc[j] for k in TH},
                     **{f"{k}_on": bool(armed[k].iloc[j]) for k in TH}, "ftd": ftd, "verdict": verdict})
    return pd.DataFrame(rows).set_index("day")


# ---------------------------------------------------------------- ledger

def new_ledger() -> dict[str, Any]:
    return {"schema": SCHEMA, "days": {}, "last_day": None}


def load(path: Path) -> dict[str, Any]:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and obj.get("schema") == SCHEMA:
            return obj
    except Exception:
        pass
    return new_ledger()


def save(ledger: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as h:
        json.dump(ledger, h, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        h.write("\n")
    os.replace(tmp, path)


def _r(x: Any, nd: int = 4) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, nd) if math.isfinite(v) else None


def record(row: pd.Series) -> dict:
    out = {"d52": _r(row["d52"]), "mri_day": row["mri_day"], "verdict": row["verdict"], "ftd": row["ftd"]}
    for k in TH:
        out[k], out[f"{k}_low"], out[f"{k}_on"] = _r(row[k]), _r(row[f"{k}_low"]), bool(row[f"{k}_on"])
    if out["ftd"]:
        out["ftd"] = {**out["ftd"], "low": _r(out["ftd"]["low"], 2)}
    return out


def update(ledger: dict, st: pd.DataFrame, session: str) -> dict:
    """Record sessions after ledger['last_day'] up to ``session`` (frozen once written)."""
    if session not in st.index:
        return ledger
    last = ledger.get("last_day")
    if last and last >= session:
        return ledger
    days = [d for d in st.index if d <= session and (not last or d > last)]
    for d in days[-KEEP:]:
        ledger["days"][d] = record(st.loc[d])
    ledger["days"] = {d: ledger["days"][d] for d in sorted(ledger["days"])[-KEEP:]}
    ledger["last_day"] = session
    return ledger


def update_ledger(root: Path, session: str, mri: pd.DataFrame | None = None) -> dict:
    path = root / LEDGER
    ledger = load(path)
    try:
        market = json.loads((root / "data" / "market_inputs.json").read_text(encoding="utf-8"))
        q = qqq_frame(market)
        m = mri if mri is not None else fetch_mri()
        if q is None or m is None:
            print("bottom check: QQQ or MRI rows missing; keeping the last recorded day", flush=True)
            return ledger
        ledger = update(ledger, states(q[q.index <= pd.Timestamp(session)], m), session)
        save(ledger, path)
    except Exception as exc:  # display + ledger only
        print(f"bottom check update skipped: {exc!r}", flush=True)
    return ledger


# ---------------------------------------------------------------- display

def _md(d: str | None) -> str:
    return "" if not d else f"{int(d[5:7])}/{int(d[8:10])}"


def _pt(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.0f}"


VERDICT = {
    "big_ftd": ("on", "大底候補＋FTD"),
    "vix_ftd": ("on", "調整の底候補＋FTD"),
    "wait": ("warn", "底値圏・FTD待ち"),
    "none": ("", "底値圏ではない"),
}


def reading(ledger: dict | None) -> dict | None:
    """The 底値チェック part of the 底のサイン panel: state word, message and rows (now, line that lights it)."""
    days = sorted((ledger or {}).get("days", {}))
    if not days:
        return None
    day = days[-1]
    r = ledger["days"][day]
    cls, word = VERDICT.get(r.get("verdict"), VERDICT["none"])
    ftd = r.get("ftd")
    live = bool(ftd) and not ftd.get("broken")
    now = (f'あり {_md(ftd["date"])}' if live else f'なし（{_md(ftd["date"])}は崩れた）' if ftd else "なし")
    line = f'終値{ftd["low"]:.2f}割れで取消' if live else "調整の安値から4日目以降"
    msg = {
        "big_ftd": "弱気相場型の大底の点灯後にFTDが出た。2010年以降8回、QQQの1年後は平均+38%で8回とも上昇、"
                   "買った後のさらなる下落は平均−8%（最悪−18%）。",
        "vix_ftd": "VIXが底値圏まで上がったあとFTDが出た。調整の底の候補。2010年以降11回、QQQの1年後は平均+16%（上昇は8回）、"
                   "買った後のさらなる下落は平均−10%（2022年前半は下げ相場の入口で失敗、最悪−24%）。",
        "wait": "底値圏の点灯はあるが、確認のFTDがまだない。FTDが出るまで買わない。"
                "VIXの点灯だけで買うと、その後さらに最大−29%下げたことがある。",
        "none": "",
    }[r.get("verdict") or "none"]
    vlow = r.get("vix_low") if r.get("vix_low") is not None else r.get("vix")
    mday = r.get("mri_day")
    rows = [("FTD 反発の確認", now, line, live),
            ("VIX点 20日の最低", _pt(vlow), f'{TH["vix"] * 100:.1f}以下', bool(r.get("vix_on"))),
            ("MRI 20日の最低", _pt(r.get("mri_low") if r.get("mri_low") is not None else r.get("mri")), f'{TH["mri"] * 100:.1f}以下', bool(r.get("mri_on")))]
    return {"day": day, "cls": cls, "word": word, "msg": msg, "rows": rows, "fired": bool(cls),
            "stale": f'MRIは{_md(mday)}の値' if mday and mday != day else "",
            "parts": f'CAPE点 {_pt(r.get("cape"))}（{TH["cape"] * 100:.1f}以下）・SKEW点 {_pt(r.get("skew"))}（{TH["skew"] * 100:.1f}以下）'}


HOW = ('<b>底値チェック</b>：点数はMRI（VIX・SKEW・CAPEを過去10年の中での位置にした0〜100、低いほど恐怖・割安）。'
       '点灯は2010年以降の下位5%に入った日から20営業日。<br/>'
       '<b>VIX点</b>：2010年以降の大きな安値10回のうち7回で点灯。ただし早く点灯しがちで、単独では買わない。<br/>'
       '<b>MRI</b>：弱気相場の大底（2020・2022・2025年）だけで点灯。2015・2016・2018年の調整では点灯しない。CAPE点・SKEW点はその中身。<br/>'
       '<b>FTD</b>：フォロースルー・デイのカードと同じ判定。点灯から20営業日以内に出て、FTDの日の安値を割っていない間だけ有効。<br/>'
       'MRI点灯＋FTD＝大底候補、VIX点灯＋FTD＝調整の底候補、点灯だけ＝FTD待ち。予想PERなどの割安度は、株価より遅れて動くので使わない。'
       'TQQQルールに足すと2018年以降の最大下落が悪化したので、表示だけ。')
