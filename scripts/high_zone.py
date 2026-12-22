"""高値圏の目印 (display and record only; the 本命 rule and the slots are unchanged).

Study (research/recheck-2026-12): in the production rule replayed over 2015-01..2026-12-21, not opening new positions
on days when QQQ closes within 1% of its 52-week closing high gave 69.5% -> 71.7% a year and, for the stocks alone,
a max DD of -26.9% -> -18.7% (win rate 30% -> 38%).  Cuts from 0.5% to 2.5% were no worse than today, 3% and more
broke down.  98% of time-shifted copies of the same mask did worse.  Weak points: 2015-20 gained only 0.3 points a
year, 2017 lost, and it is one of about 400 variations looked at.  So it is written down, not applied: every published
本命 carries the mark of its day and is checked 20 and 60 sessions later.

The marks are derived from the public signal ledger (track-record/signals.json) and QQQ's closes, so there is no
extra state to keep.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pandas as pd

import fold
import sector_heat as sh

CARD_ID = "high-zone"
STATE_ID = "high-zone-state"
STYLE_ID = "high-zone-style"
CUT = -0.01       # within 1% of the 52-week closing high
LOOKBACK = 252
STARTED = "2026-12-22"


def distance(qqq: pd.Series) -> pd.Series:
    """QQQ's close against its highest close of the last 252 sessions (today included)."""
    s = qqq.dropna().sort_index()
    return s / s.rolling(LOOKBACK, min_periods=200).max() - 1


def build(frame: pd.DataFrame, qqq: pd.Series, ledger: dict, session: str) -> dict | None:
    dist = distance(qqq)
    day = pd.Timestamp(session)
    if day not in dist.index or pd.isna(dist[day]):
        return None
    entries = []
    for d in sorted((ledger or {}).get("sessions") or {}):
        t = pd.Timestamp(d)
        if d > session or t not in dist.index or pd.isna(dist[t]):
            continue
        for row in ledger["sessions"][d].get("best") or []:
            if row.get("t"):
                entries.append({"session": d, "t": str(row["t"]).upper(), "dist": round(float(dist[t]) * 100, 2),
                                "hot": bool(dist[t] > CUT)})
    if entries:
        close, opn = sh._pivots(frame[frame["ticker"].astype(str).str.upper().isin({e["t"] for e in entries})])
        sh.outcomes(entries, close, opn)
    return {"session": session, "dist": round(float(dist[day]) * 100, 1), "near": bool(dist[day] > CUT),
            "today": [e["t"] for e in entries if e["session"] == session], "summary": sh.summary(entries),
            "logged": len(entries), "first": entries[0]["session"] if entries else None}


# ---------------------------------------------------------------- rendering
def _md(day: str) -> str:
    return f"{int(day[5:7])}/{int(day[8:10])}"


def card_html(state: dict) -> str:
    e = html.escape
    dist, near, sm = sh._s(state["dist"]), state["near"], state["summary"]
    key = f'QQQは52週高値から{dist}｜今日は{"高値圏" if near else "高値圏ではない"}｜記録{state["logged"]}件'
    today = state["today"]
    if near:
        lead = (f'<div class="hz-p">QQQの終値は52週高値から<b>{dist}</b>。1%以内なので、この案なら<b>新規を見送る日</b>です。'
                + (f'今日の本命{len(today)}件（{e("・".join(today))}）はルールどおり買いの対象のまま、印だけ付けて記録します。'
                   if today else '今日の本命はありません。') + '</div>')
    else:
        lead = (f'<div class="hz-p">QQQの終値は52週高値から<b>{dist}</b>。1%より離れているので、'
                'この案で新規を見送る日ではありません（200日線の下での新規停止など、今のルールはそのまま）。</div>')

    def row(name: str, x: dict) -> str:
        return (f'<tr><td>{name}</td><td>{x["n"]}件</td><td>{sh._s(x["r20"])}<small>{x["n20"]}件</small></td>'
                f'<td>{sh._s(x["r60"])}<small>{x["n60"]}件</small></td></tr>')

    since = ""
    if state.get("first") and state["first"] < STARTED:
        since = f'{_md(state["first"])}〜12/21の本命には、公開済みの記録と当日の終値からさかのぼって印を付けました。'
    body = (lead
            + '<div class="hz-h">記録（公開した本命の、その後の平均）</div>'
            + '<table class="hz-t"><tr><th>本命が出た日</th><th>件数</th><th>20日後</th><th>60日後</th></tr>'
            + row("高値圏（1%以内）", sm["hot"]) + row("それ以外", sm["cold"]) + '</table>'
            + f'<div class="hz-p hz-mut">翌営業日の寄りから測った値で、損切りや手仕舞いは入れていません。{since}</div>'
            + '<div class="hz-p">過去検証（2015年1月〜2026年12月21日）では、QQQが52週高値から1%以内の日に新規を買わないと、'
              '年率69.5%→71.7%、個別株だけの最大DD−26.9%→−18.7%、勝率30%→38%でした。基準を0.5〜2.5%に動かしても今のルール以上、3%以上では崩れます。</div>'
            + '<div class="hz-p">ただし、2015〜20年の上乗せは年0.3ptだけで、2017年は悪化しました。約400通り試した中の1つなので、'
              '偶然の分もあります。だからルールには入れず、実際の結果を記録して確かめます。</div>'
            + '<div class="hz-p hz-mut">表示と記録だけで、本命の選び方・枠・手仕舞いは変えません（research/recheck-2026-12）。</div>')
    raw = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("</", "<\\/")
    return (f'<div class="card hz-card" id="{CARD_ID}">'
            + fold.card("high-zone", '<h2>高値圏の目印<span class="h2en">High Zone (tracking)</span></h2>', e(key), body)
            + f'<script id="{STATE_ID}" type="application/json">{raw}</script><span class="hz-end"></span></div>')


STYLE = (
    f'<style id="{STYLE_ID}">'
    '.hz-card .hz-p{font-size:12.5px;line-height:1.65;color:var(--ds-ink-2,#46443d);margin:4px 0}'
    '.hz-card .hz-mut{font-size:11.5px;color:var(--ds-muted,#6b685e)}'
    '.hz-card .hz-h{font-size:13px;font-weight:800;color:var(--ds-ink,#1c1b19);margin:10px 0 2px}'
    '.hz-card .hz-t{width:100%;border-collapse:collapse;font-size:12px;margin:4px 0}'
    '.hz-card .hz-t th{font-size:11px;font-weight:600;color:var(--ds-muted,#6b685e);text-align:left;padding:3px 4px}'
    '.hz-card .hz-t td{padding:5px 4px;border-top:1px solid var(--ds-line,#dedbd2);text-align:left;white-space:normal;color:var(--ds-ink-2,#46443d)}'
    '.hz-card .hz-t td small{margin-left:5px;font-size:11px;color:var(--ds-muted,#6b685e)}.hz-card .hz-end{display:none}'
    '</style>'
)
CARD_RE = re.compile(rf'<div class="card hz-card" id="{CARD_ID}">.*?<span class="hz-end"></span></div>', re.S)
STATE_RE = re.compile(rf'<script id="{STATE_ID}" type="application/json">(.*?)</script>', re.S)
STYLE_RE = re.compile(rf'<style id="{STYLE_ID}">.*?</style>', re.S)


def apply(text: str, state: dict | None) -> str:
    """Below 過熱セクターの目印 (or the swing card when that one is missing)."""
    if not state:
        return text
    card = card_html(state)
    if CARD_RE.search(text):
        out = CARD_RE.sub(lambda _: card, text, count=1)
    else:
        m = sh.CARD_RE.search(text)
        at = m.end() if m else sh._after_anchor(text)
        if at is None:
            print("high zone: swing screener card not found; card not inserted", flush=True)
            return text
        out = text[:at] + card + text[at:]
    out = STYLE_RE.sub("", out)
    out = out.replace("</head>", STYLE + "</head>", 1) if "</head>" in out else out
    return fold.ensure(out)


def embedded_state(text: str) -> dict | None:
    m = STATE_RE.search(text)
    if not m:
        return None
    try:
        return json.loads(m.group(1).replace("<\\/", "</"))
    except ValueError:
        return None


def rerender(text: str, root: Path) -> str:
    return apply(text, embedded_state(text))


def run(text: str, frame: pd.DataFrame, root: Path, session: str) -> str:
    import decline_anatomy as da
    market = da.load_market(root)
    px = da._closes(market) if market else None
    try:
        ledger = json.loads((root / "track-record" / "signals.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ledger = {}
    state = None if px is None or "QQQ" not in px else build(frame, px["QQQ"], ledger, session)
    if state is None:
        print("high zone: inputs not usable; keeping the page as is", flush=True)
        return rerender(text, root)
    print(f"high zone: QQQ {state['dist']}% near={state['near']} logged={state['logged']}", flush=True)
    return apply(text, state)
