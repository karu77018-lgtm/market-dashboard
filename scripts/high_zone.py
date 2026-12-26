"""高値圏・金利の目印 (display and record only).  Since the 2026-12-28 publication the first-buy size also looks at QQQ's
distance from its high (swing_allocation.entry_weight, 2%); this card keeps tracking the stricter "no new buys" idea.

Study (research/recheck-2026-12): in the production rule replayed over 2015-01..2026-12-21, not opening new positions
on days when QQQ closes within 1% of its 52-week closing high gave 69.5% -> 71.7% a year and, for the stocks alone,
a max DD of -26.9% -> -18.7% (win rate 30% -> 38%).  Cuts from 0.5% to 2.5% were no worse than today, 3% and more
broke down.  98% of time-shifted copies of the same mask did worse.  Weak points: 2015-20 gained only 0.3 points a
year, 2017 lost, and it is one of about 400 variations looked at.  So it is written down, not applied: every published
本命 carries the mark of its day and is checked 20 and 60 sessions later.

Second mark (added 2026-12-22, research/recheck-2026-12b): the 10-year yield's 20-session change is in the top 20% of
its last 756 sessions.  Alone 71.3%; either mark 74.0% (stocks alone 26.8% / -16.5%, win rate 46%), 72.6% when read a
day late, 70.6% without the three stretches that helped most.  Neither changes the whole account's max DD (-39.7%, the
TQQQ sleeve).  seed/high-zone-rate.json keeps the yield closes, because the refresh carries fewer sessions than needed.

The marks are derived from the public signal ledger (track-record/signals.json) and QQQ's closes, so there is no
extra state to keep besides the yield closes.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pandas as pd

import decline_anatomy as da
import fold
import sector_heat as sh

CARD_ID = "high-zone"
STATE_ID = "high-zone-state"
STYLE_ID = "high-zone-style"
CUT = -0.01       # within 1% of the 52-week closing high
LOOKBACK = 252
STARTED = "2026-12-22"
RATE_SEED = "seed/high-zone-rate.json"
RATE_DAYS, RATE_WINDOW, RATE_TOP = 20, 756, 0.80


def distance(qqq: pd.Series) -> pd.Series:
    """QQQ's close against its highest close of the last 252 sessions (today included)."""
    s = qqq.dropna().sort_index()
    return s / s.rolling(LOOKBACK, min_periods=200).max() - 1


def load_rate(root: Path) -> dict[str, float]:
    try:
        return dict(json.loads((root / RATE_SEED).read_text(encoding="utf-8")).get("closes") or {})
    except (OSError, ValueError):
        return {}


def extend_rate(root: Path, closes: pd.Series | None, session: str) -> pd.Series:
    """The stored yield closes plus the refresh's sessions from the last stored one on (that one is replaced); saved."""
    kept = load_rate(root)
    last = max(kept, default="")
    if closes is not None:
        fresh = {str(d.date()): round(float(v), 3) for d, v in closes.dropna().items() if last <= str(d.date()) <= session}
        if fresh and {**kept, **fresh} != kept:
            kept.update(fresh)
            note = "10-year Treasury yield (^TNX close, %) on QQQ sessions; never trimmed: old marks need three years behind them"
            try:
                (root / RATE_SEED).write_text(json.dumps({"note": note, "closes": dict(sorted(kept.items()))}, separators=(",", ":")),
                                              encoding="utf-8")
            except OSError as exc:
                print(f"high zone: yield seed not written: {exc!r}", flush=True)
    s = pd.Series(kept, dtype=float)
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def rate_marks(rate: pd.Series) -> pd.DataFrame:
    """chg: 20-session change in points; line: top-20% line of the last 756 changes; hot: at or above it (None = unknown)."""
    chg = (rate - rate.shift(RATE_DAYS)).round(4)
    roll = chg.rolling(RATE_WINDOW, min_periods=RATE_WINDOW)
    rank = roll.rank(pct=True)
    return pd.DataFrame({"chg": chg, "line": roll.quantile(RATE_TOP), "hot": (rank >= RATE_TOP).where(rank.notna(), None)})


def _group(entries: list[dict], test) -> dict:
    return sh.summary([{**e, "hot": bool(test(e))} for e in entries])["hot"]


def build(frame: pd.DataFrame, qqq: pd.Series, ledger: dict, session: str, rate: pd.Series | None = None) -> dict | None:
    dist = distance(qqq)
    day = pd.Timestamp(session)
    if day not in dist.index or pd.isna(dist[day]):
        return None
    marks = rate_marks(rate) if rate is not None and len(rate) else pd.DataFrame(columns=["chg", "line", "hot"])
    up = lambda t: None if t not in marks.index or marks.at[t, "hot"] is None else bool(marks.at[t, "hot"])  # noqa: E731
    entries = []
    for d in sorted((ledger or {}).get("sessions") or {}):
        t = pd.Timestamp(d)
        if d > session or t not in dist.index or pd.isna(dist[t]):
            continue
        for row in ledger["sessions"][d].get("best") or []:
            if row.get("t"):
                entries.append({"session": d, "t": str(row["t"]).upper(), "near": bool(dist[t] > CUT), "rate": up(t)})
    if entries:
        close, opn = sh._pivots(frame[frame["ticker"].astype(str).str.upper().isin({e["t"] for e in entries})])
        sh.outcomes(entries, close, opn)
    now = up(day)
    return {"session": session, "dist": round(float(dist[day]) * 100, 1), "near": bool(dist[day] > CUT),
            "rate": None if now is None else {"chg": round(float(marks.at[day, "chg"]), 2), "line": round(float(marks.at[day, "line"]), 2),
                                              "y": round(float(rate[day]), 2), "hot": now},
            "today": [e["t"] for e in entries if e["session"] == session],
            "groups": {"any": _group(entries, lambda e: e["near"] or e["rate"]), "near": _group(entries, lambda e: e["near"]),
                       "rate": _group(entries, lambda e: e["rate"]),
                       "none": _group(entries, lambda e: not e["near"] and not e["rate"])},
            "logged": len(entries), "first": entries[0]["session"] if entries else None}


# ---------------------------------------------------------------- rendering
def _md(day: str) -> str:
    return f"{int(day[5:7])}/{int(day[8:10])}"


def card_html(state: dict) -> str:
    e = html.escape
    dist, near, r, g = sh._s(state["dist"]), state["near"], state["rate"], state["groups"]
    pt = lambda v: f"{v:+.2f}pt".replace("-", "−")  # noqa: E731
    lit = [w for w, on in (("高値圏", near), ("金利急上昇", bool(r and r["hot"]))) if on]
    key = f'今日は{"・".join(lit) + "に点灯" if lit else "点灯なし"}｜QQQは52週高値から{dist}｜記録{state["logged"]}件'
    row = lambda name, on, now, line: (f'<tr><td>{name}</td><td>{now}</td><td>{line}</td>'  # noqa: E731
                                       f'<td><b>{"−" if on is None else "点灯" if on else "消灯"}</b></td></tr>')
    lead = ('<table class="hz-t"><tr><th>目印</th><th>今</th><th>点灯の線</th><th>判定</th></tr>'
            + row("高値圏<small>QQQの52週高値から</small>", near, dist, "−1%以内")
            + (row("金利急上昇<small>米10年金利の20日の変化</small>", r["hot"], f'{pt(r["chg"])}<small>{r["y"]:.2f}%</small>', f'{pt(r["line"])}以上')
               if r else row("金利急上昇<small>米10年金利の20日の変化</small>", None, "未取得", "過去3年の上位20%")) + '</table>')
    today = state["today"]
    if lit:
        lead += ('<div class="hz-p">どちらか1つでも点灯しているので、この案なら<b>新規を見送る日</b>です。'
                 + (f'今日の本命{len(today)}件（{e("・".join(today))}）はルールどおり買いの対象のまま、印だけ付けて記録します（QQQが2%以内の日は初回を1/12に小さくするのが今のルール）。'
                    if today else '今日の本命はありません。') + '</div>')
    else:
        lead += ('<div class="hz-p">この案で新規を見送る日ではありません（200日線の下での新規停止など、今のルールはそのまま）。</div>')

    def rec(name: str, x: dict) -> str:
        return (f'<tr><td>{name}</td><td>{x["n"]}件</td><td>{sh._s(x["r20"])}<small>{x["n20"]}件</small></td>'
                f'<td>{sh._s(x["r60"])}<small>{x["n60"]}件</small></td></tr>')

    since = ""
    if state.get("first") and state["first"] < STARTED:
        since = f'{_md(state["first"])}〜12/21の本命には、公開済みの記録と当日の終値からさかのぼって印を付けました。'
    body = (lead
            + '<div class="hz-h">記録（公開した本命の、その後の平均）</div>'
            + '<table class="hz-t"><tr><th>本命が出た日</th><th>件数</th><th>20日後</th><th>60日後</th></tr>'
            + rec("どちらか点灯", g["any"]) + rec("うち高値圏", g["near"]) + rec("うち金利急上昇", g["rate"]) + rec("点灯なし", g["none"]) + '</table>'
            + f'<div class="hz-p hz-mut">翌営業日の寄りから測った値で、損切りや手仕舞いは入れていません。両方点灯の日は両方の行に入ります。{since}</div>'
            + '<div class="hz-h">過去検証（2015年1月〜2026年12月21日）</div>'
            + '<table class="hz-t"><tr><th>新規を見送る日</th><th>年率</th><th>株だけの最大DD</th><th>勝率</th></tr>'
            + ''.join(f'<tr><td>{a}</td><td>{b}%</td><td>−{c}%</td><td>{d}%</td></tr>' for a, b, c, d in BACKTEST) + '</table>'
            + '<div class="hz-p">「どちらか」は、判定が1日遅れても72.6%、効いた上位3回を除いても70.6%で、今のルール以上でした。'
              '資産全体の最大DDは−39.7%のまま変わりません（主因はTQQQルール枠）。</div>'
            + '<div class="hz-p">ただし、2015〜20年の上乗せは年1.3ptだけで、2017年は84%→65%に悪化し、地合いOKの日の約半分で新規が止まります。'
              '千通り以上試した中の1つなので、偶然の分もあります。だから見送りはルールに入れず、実際の結果を記録して確かめます。2026年12月28日の判定からは、見送る代わりにQQQが高値2%以内の日の初回を1/12に小さくしています（Rulesタブ4）。</div>'
            + '<div class="hz-p hz-mut">金利の線は、米10年金利の20営業日の変化が過去3年（756営業日）の上位20%に入る水準。'
              'この目印そのものは表示と記録だけで、本命の選び方・枠・手仕舞いは変えません（research/recheck-2026-12・recheck-2026-12b）。</div>')
    raw = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("</", "<\\/")
    return (f'<div class="card hz-card" id="{CARD_ID}">'
            + fold.card("high-zone", '<h2>高値圏・金利の目印<span class="h2en">High Zone &amp; Rates (tracking)</span></h2>', e(key), body)
            + f'<script id="{STATE_ID}" type="application/json">{raw}</script><span class="hz-end"></span></div>')


# no new buys on ...: a year %, max DD of the stocks alone %, win rate %
BACKTEST = (("なし（今のルール）", 69.5, 26.9, 30), ("高値圏だけ", 71.7, 18.7, 38), ("金利急上昇だけ", 71.3, 20.7, 34), ("どちらか", "74.0", 16.5, 46))

STYLE = (
    f'<style id="{STYLE_ID}">'
    '.hz-card .hz-p{font-size:12.5px;line-height:1.65;color:var(--ds-ink-2,#46443d);margin:4px 0}'
    '.hz-card .hz-mut{font-size:11.5px;color:var(--ds-muted,#6b685e)}'
    '.hz-card .hz-h{font-size:13px;font-weight:800;color:var(--ds-ink,#1c1b19);margin:10px 0 2px}'
    '.hz-card .hz-t{width:100%;border-collapse:collapse;font-size:12px;margin:4px 0}'
    '.hz-card .hz-t th{font-size:11px;font-weight:600;color:var(--ds-muted,#6b685e);text-align:left;padding:3px 4px}'
    '.hz-card .hz-t td{padding:5px 4px;border-top:1px solid var(--ds-line,#dedbd2);text-align:left;white-space:normal;color:var(--ds-ink-2,#46443d)}'
    '.hz-card .hz-t td small{display:block;font-size:11px;color:var(--ds-muted,#6b685e)}.hz-card .hz-end{display:none}'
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
    state = embedded_state(text)
    return apply(text, state) if state and "groups" in state else text      # a card from before the yield mark stays as it is


def run(text: str, frame: pd.DataFrame, root: Path, session: str) -> str:
    market = da.load_market(root)
    px = da._closes(market) if market else None
    try:
        ledger = json.loads((root / "track-record" / "signals.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ledger = {}
    state = None if px is None or "QQQ" not in px else build(
        frame, px["QQQ"], ledger, session, extend_rate(root, px.get("^TNX"), session))
    if state is None:
        print("high zone: inputs not usable; keeping the page as is", flush=True)
        return rerender(text, root)
    print(f"high zone: QQQ {state['dist']}% near={state['near']} rate={state['rate']} logged={state['logged']}", flush=True)
    return apply(text, state)
