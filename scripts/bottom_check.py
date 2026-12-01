"""底値チェック (display + ledger only), placed under the 底アラート card.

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

import html
import json
import math
import os
import re
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LEDGER = Path("track-record/bottom-check.json")
SCHEMA = "bottom-check.1"
CARD_ID = "bottom-check-card"
STYLE_ID = "bottom-check-style"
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


def _lamp(on: bool) -> str:
    return '<span class="bck-l bck-l-on">点灯</span>' if on else '<span class="bck-l">消灯</span>'


VERDICT = {
    "big_ftd": ("on", "大底候補＋FTD"),
    "vix_ftd": ("on", "調整の底候補＋FTD"),
    "wait": ("warn", "底値圏・FTD待ち"),
    "none": ("", "底値圏ではない"),
}


def card_html(ledger: dict | None) -> str:
    e = html.escape
    days = sorted((ledger or {}).get("days", {}))
    if not days:
        return ""
    day = days[-1]
    r = ledger["days"][day]
    cls, word = VERDICT.get(r.get("verdict"), VERDICT["none"])
    ftd = r.get("ftd")
    if ftd and not ftd.get("broken"):
        ftd_txt = f'FTDあり（{_md(ftd["date"])}・{ftd["age"]}営業日前、安値{ftd["low"]:.2f}を割ったら取り消し）'
    elif ftd:
        ftd_txt = f'FTDなし（{_md(ftd["date"])}のFTDは安値割れで崩れた）'
    else:
        ftd_txt = "FTDなし"
    msg = {
        "big_ftd": "弱気相場型の大底の点灯後にFTDが出た。2010年以降8回、QQQの1年後は平均+38%で8回とも上昇、"
                   "買った後のさらなる下落は平均−8%（最悪−18%）。",
        "vix_ftd": "VIXが底値圏まで上がったあとFTDが出た。調整の底の候補。2010年以降11回、QQQの1年後は平均+16%（上昇は8回）、"
                   "買った後のさらなる下落は平均−10%（2022年前半は下げ相場の入口で失敗、最悪−24%）。",
        "wait": "底値圏の点灯はあるが、確認のFTDがまだない。FTDが出るまで買わない。"
                "VIXの点灯だけで買うと、その後さらに最大−29%下げたことがある。",
        "none": "",
    }[r.get("verdict") or "none"]
    vlow = r.get("vix_low")
    vix_sub = f'（直近20日の最低 {_pt(vlow)}）' if vlow is not None and vlow < (r.get("vix") or 1) - 0.005 else ""
    mday = r.get("mri_day")
    stale = f'・MRIは{_md(mday)}の値' if mday and mday != day else ""
    d52_txt = f'{(r.get("d52") or 0) * 100:+.1f}%'.replace("-", "−")
    rows = (
        f'<div class="bck-row"><span class="bck-k">① 値動き<small>判断はここ</small></span><span class="bck-v">'
        f'QQQ 52週高値から <b>{d52_txt}</b>・{e(ftd_txt)}</span></div>'
        f'<div class="bck-row"><span class="bck-k">② パニック</span><span class="bck-v">{_lamp(r.get("vix_on"))} '
        f'VIX点 <b>{_pt(r.get("vix"))}</b>{vix_sub}　底値圏は{TH["vix"] * 100:.1f}以下</span></div>'
        f'<div class="bck-row"><span class="bck-k">③ 大底の種類</span><span class="bck-v">{_lamp(r.get("mri_on"))} '
        f'MRI <b>{_pt(r.get("mri"))}</b>（{TH["mri"] * 100:.1f}以下）・CAPE点 <b>{_pt(r.get("cape"))}</b>'
        f'（{TH["cape"] * 100:.1f}以下）・SKEW点 <b>{_pt(r.get("skew"))}</b>（{TH["skew"] * 100:.1f}以下）</span></div>'
    )
    return (f'<div class="bck-card bck-{cls or "none"}" id="{CARD_ID}" data-day="{e(day)}">'
            f'<div class="bck-top"><span class="bck-h">底値チェック</span><span class="bck-m">{e(word)}</span>'
            f'<span class="bck-d">{_md(day)} 終値{e(stale)}</span></div>'
            + (f'<div class="bck-msg">{msg}</div>' if msg else "")
            + rows
            + '<div class="bck-note">予想PERなどの割安度は使わない。利益予想は株価より遅れて動くので、天井でも底でも当てにならない。</div>'
            '<details class="bck-more"><summary>判定のしかた</summary><div class="bck-note">'
            '点数はMRI（VIX・SKEW・CAPEを過去10年の中での位置にした0〜100、低いほど恐怖・割安）。'
            '点灯は2010年以降の下位5%に入った日から20営業日。<br/>'
            '<b>②VIX</b>：2010年以降の大きな安値10回のうち7回で点灯。ただし早く点灯しがちで、単独では買わない。<br/>'
            '<b>③MRI</b>：弱気相場の大底（2020・2022・2025年）だけで点灯。2015・2016・2018年の調整では点灯しない。CAPE点・SKEW点はその中身。<br/>'
            '<b>①FTD</b>：フォロースルー・デイのカードと同じ判定。点灯から20営業日以内に出て、FTDの日の安値を割っていない間だけ有効。<br/>'
            '判定：MRI点灯＋FTD＝大底候補、VIX点灯＋FTD＝調整の底候補、点灯だけ＝FTD待ち。'
            'TQQQルールに足すと、値動きだけの条件（QQQ−25%＋FTD）と差がなく2018年以降の最大下落が悪化したので、表示だけ。'
            '信用スプレッドは2010年以降2020年しか反応せず使わない。</div></details></div>')


STYLE = (f'<style id="{STYLE_ID}">.bck-card{{border-radius:12px;padding:8px 14px;margin:8px 0;border:1px solid #d7d3c7;'
         'background:#f7f6f1}.bck-card.bck-on{background:rgba(34,197,94,.08);border-color:rgba(34,197,94,.45)}'
         '.bck-card.bck-warn{background:#f3ecd6;border-color:#e0cf98}'
         '.bck-top{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px}.bck-h{font-weight:800;font-size:14px;color:#1b1a18}'
         '.bck-m{font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:#fff;border:1px solid #d7d3c7;color:#565243}'
         '.bck-d{font-size:11px;color:#8a877c;margin-left:auto}.bck-msg{font-size:12px;color:#3f3d35;line-height:1.6;margin-top:6px}'
         '.bck-row{display:flex;gap:8px;font-size:12px;color:#3f3d35;line-height:1.55;margin-top:6px;align-items:baseline}'
         '.bck-k{flex:0 0 78px;font-weight:700;color:#1b1a18}.bck-k small{display:block;font-weight:400;font-size:10px;color:#8a877c}'
         '.bck-v{flex:1;min-width:0;overflow-wrap:anywhere}'
         '.bck-l{display:inline-block;font-size:10px;font-weight:700;padding:0 6px;border-radius:999px;border:1px solid #d7d3c7;color:#8a877c;background:#fff}'
         '.bck-l-on{color:#8a5a00;border-color:#e0cf98;background:#fbf3dc}'
         '.bck-note{font-size:11.5px;color:#565243;line-height:1.6;margin-top:6px}.bck-more summary{font-size:11.5px;color:#467ed6;cursor:pointer}'
         '.bck-more{margin-top:4px}</style>')


def _div_end(text: str, pos: int) -> int | None:
    depth = 0
    for tag in re.finditer(r"<(/?)div\b[^>]*>", text[pos:]):
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            return pos + tag.end()
    return None


def _remove(text: str, cid: str) -> str:
    m = re.search(rf'<div[^>]*\bid="{cid}"', text)
    if not m:
        return text
    end = _div_end(text, m.start())
    return text if end is None else text[:m.start()] + text[end:]


def apply(text: str, ledger: dict | None, after_ids: tuple[str, ...] = ("bottom-alert-card", "tqqq-rule-card")) -> str:
    """Place the card right after the 底アラート card (or the TQQQ card), replacing an existing one."""
    card = card_html(ledger)
    text = _remove(text, CARD_ID)
    text = re.sub(rf'<style id="{STYLE_ID}">.*?</style>', "", text, count=1, flags=re.S)
    if not card:
        return text
    for after_id in after_ids:
        m = re.search(rf'<div[^>]*\bid="{after_id}"', text)
        if not m:
            continue
        end = _div_end(text, m.start())
        if end is None:
            continue
        text = text[:end] + card + text[end:]
        return text.replace("</head>", STYLE + "</head>", 1)
    return text
