"""青の地図 (own tab, display only): how many stocks are in the swing rule's up-trend state, and in which themes.

"青" is the same state as the TradingView indicator "Trend Color v3" (stock mode, always judged on daily bars):
  青 trend template and weekly SAR bull and close >= 21-day EMA of lows / 黄 the same but under that EMA /
  緑 only one of trend template and weekly SAR / 赤 neither.   濃い青 while QQQ is above its 200-day line, 薄い青 below it.
Counted among liquid names (close >= $10, 50-day average dollar volume >= $20M).
The weekly SAR is read once the week's last session has closed (Thursday when Friday is a holiday), as TradingView and the
swing screener do.
The index card is the indicator's index mode (index_color.py).

It never changes MC57, V38, Massive, FRED, the swing rules or publication logic; nothing here is an entry signal.
Local study (2015-2026, current listings): neither the market's 青 share nor a theme's share or its change separated
the next 20 / 60 sessions in both halves, so the page describes where strength is and says so.

State: seed/blue-map-state.json (also embedded in the page, so display-only runs can redraw it).
seed/blue-history.json: daily 青 share since 2015 (local calculation) for the percentile.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

TAB_ID = "t-blue"
STATE_ID, STYLE_ID = "blue-map-state", "blue-map-style"
SEED, HISTORY = "seed/blue-map-state.json", "seed/blue-history.json"
NAV_START, NAV_END = "<!-- BLUE_MAP_NAV_START -->", "<!-- BLUE_MAP_NAV_END -->"
SEC_START, SEC_END = "<!-- BLUE_MAP_START -->", "<!-- BLUE_MAP_END -->"
MIN_PRICE, MIN_DV = 10.0, 20e6
DAYS, WEEKS = 252, 13            # one-year line; weekly columns of the theme map (today, 5, 10 ... 60 sessions ago)
MIN_N, SOLID_N = 8, 15           # liquid names a theme needs to be listed / to lead the lists (small ones jump on one stock)
STRONG, MOVE = 10.0, 5.0         # points above the market share / points over 20 sessions
PALE = {1: "#9db8ea", 4: "#a9d6b9", 2: "#eed78f", 3: "#e9a3c4"}   # 薄い colours (薄い赤 is rose, as in the indicator)
COL = {1: "#2f62c9", 4: "#3f9a63", 2: "#d9a520", 3: "#c94f43"}
NAME = {1: "青", 4: "緑", 2: "黄", 3: "赤"}
MEAN = {1: "上昇トレンド", 4: "様子見", 2: "短期線割れ", 3: "対象外"}
GROUPS = (("up", "広がっている", "強く、20日前より増えた"), ("hold", "強さが続いている", "強く、20日前と大差なし"),
          ("fade", "しぼんでいる", "20日前より減った"), ("start", "出始め", "まだ少ないが、20日前より増えた"))


def _e(s) -> str:
    return html.escape(str(s), quote=True)


def _sg(v, nd: int = 0) -> str:
    if v is None:
        return "—"
    return f"{v:+.{nd}f}".replace("-", "−") if round(v, nd) else "0"


# ---------------------------------------------------------------- compute (daily refresh)
def states(frame: pd.DataFrame, tickers: list[str], days: int) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """1/4/2/3 per session x ticker (NaN = not liquid or not enough history), last ``days`` sessions."""
    from breakout_health import _weekly_up
    from market_calendar import last_session_of_week
    f = frame[frame["ticker"].isin(tickers)].dropna(subset=["close"]).drop_duplicates(["date", "ticker"], keep="last")
    w = {k: f.pivot(index="date", columns="ticker", values=k).sort_index() for k in ("high", "low", "close", "volume")}
    c, h, l = w["close"], w["high"], w["low"]
    s50, s150, s200 = (c.rolling(n).mean() for n in (50, 150, 200))
    dv = (c * w["volume"]).rolling(50, min_periods=40).mean()
    liquid = (c >= MIN_PRICE) & (dv >= MIN_DV) & s200.shift(20).notna()
    keep = liquid.columns[liquid.iloc[-days:].any()]
    c, h, l, s50, s150, s200, dv, liquid = (x[keep] for x in (c, h, l, s50, s150, s200, dv, liquid))
    hi = h.rolling(252, min_periods=200).max()
    tt = (c > s50) & (s50 > s150) & (s150 > s200) & (s200 > s200.shift(20)) & (c >= 0.75 * hi)
    el = l.ewm(span=21, adjust=False).mean()
    idx = c.index
    ends = idx.to_period("W-FRI").to_timestamp(how="end").normalize().to_numpy("datetime64[ns]")
    done = np.asarray([last_session_of_week(d) for d in idx])
    wk = np.zeros(c.shape, bool)
    for j, t in enumerate(keep):       # completed weeks only
        r = _weekly_up(h[t], l[t], c[t])
        if r is None:
            continue
        e, up = r
        k = np.where(done, np.searchsorted(e, ends, side="right"), np.searchsorted(e, ends, side="left")) - 1
        wk[:, j] = np.where(k >= 9, np.asarray(up)[np.maximum(k, 0)], False)
    bull = tt.to_numpy() & wk
    st = np.where(bull & (c >= el).to_numpy(), 1, np.where(bull, 2, np.where(tt.to_numpy() | wk, 4, 3))).astype(float)
    out = pd.DataFrame(st, index=idx, columns=keep).where(liquid).iloc[-days:]
    return out, {"close": c, "hi": hi, "dv": dv, "liquid": liquid}


def _share(st: pd.DataFrame, cols: list[str], back: int) -> tuple[int, int]:
    r = st[cols].iloc[-1 - back]
    return int((r == 1).sum()), int(r.notna().sum())


def _pct(b: int, n: int) -> float | None:
    return round(b / n * 100, 1) if n else None


def compute(frame: pd.DataFrame, det: dict, session: str) -> dict | None:
    st, w = states(frame, [t for t in det], DAYS + 5)
    if len(st) < 5 * WEEKS or str(st.index[-1].date()) != session:
        return None
    n, b = st.notna().sum(axis=1), (st == 1).sum(axis=1)
    share = (b / n.where(n > 0) * 100).round(2)
    sec = {t: re.sub(r"^\d+\.\s*", "", str(det[t].get("sec") or "")).strip() or "その他" for t in st.columns}
    sth = {t: str(det[t].get("sth") or "").strip() or "その他" for t in st.columns}
    backs = [5 * i for i in range(WEEKS)]

    def rows(label: dict) -> list[dict]:
        members: dict[str, list[str]] = {}
        for t, g in label.items():
            members.setdefault(g, []).append(t)
        out = []
        for g, cols in members.items():
            bn = [_share(st, cols, k) for k in backs]
            if bn[0][1] < MIN_N or g == "その他":
                continue
            out.append({"g": g, "b": bn[0][0], "n": bn[0][1], "h": [_pct(*x) if x[1] >= 5 else None for x in bn]})
        return sorted(out, key=lambda r: (-r["h"][0], -r["b"], r["g"]))

    c, last = w["close"], st.iloc[-1]
    rs = (c.iloc[-1] / c.iloc[-190] - 1).where(w["liquid"].iloc[-1]).rank(pct=True) * 100
    blue = st == 1
    stocks = []
    for t in last.index[last == 1]:
        run = blue[t].to_numpy()[::-1]
        k = int(np.argmin(run)) if not run.all() else len(run)
        stocks.append({"t": t, "g": sth[t], "s": sec[t], "rs": None if pd.isna(rs[t]) else int(round(rs[t])), "d": k,
                       "c5": round((c[t].iloc[-1] / c[t].iloc[-6] - 1) * 100, 1),
                       "hi": round((c[t].iloc[-1] / w["hi"][t].iloc[-1] - 1) * 100, 1), "dv": round(w["dv"][t].iloc[-1] / 1e6)})
    stocks.sort(key=lambda r: (-(r["rs"] or 0), r["t"]))
    was = st.iloc[-6]
    new = [t for t in last.index if last[t] == 1 and was[t] != 1 and pd.notna(was[t])]
    out_ = [[t, int(last[t])] for t in last.index if was[t] == 1 and last[t] != 1 and pd.notna(last[t])]
    return {"session": session, "days": [str(d.date()) for d in st.index[-DAYS:]], "share": share.iloc[-DAYS:].tolist(),
            "count": {str(k): [int((st.iloc[-1 - i] == k).sum()) for i in (0, 1, 5, 20, 60)] for k in (1, 4, 2, 3)},
            "n": [int(n.iloc[-1 - i]) for i in (0, 1, 5, 20, 60)], "sec": rows(sec), "sth": rows(sth), "stocks": stocks,
            "new": new, "out": out_, "lab": {t: sth[t] for t in [x[0] for x in out_]}}


# ---------------------------------------------------------------- reading
def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def percentile(st: dict, root: Path) -> int | None:
    h = _json(root / HISTORY)
    vals = list(h.get("share") or [])
    vals += [v for d, v in zip(st["days"], st["share"]) if d > str(h.get("end") or "9999")]
    return round(sum(1 for v in vals if v < st["share"][-1]) / len(vals) * 100) if len(vals) > 500 else None


def gate_line(days: list[str], root: Path) -> str:
    """1 / 0 per session = QQQ above / below its 200-day line, '-' unknown.

    post_cards.five_years joins the site's 10-year index history to the latest sessions; the stored card state alone
    has 260 sessions, too few for a 200-day average on its older days."""
    try:
        import post_cards
        d, _, g = post_cards.five_years(_json(root / post_cards.SEED), root)
        by = dict(zip(d, g))
    except Exception:
        by = {}
    return "".join("-" if by.get(x) is None else "1" if by[x] else "0" for x in days)


def gate(st: dict) -> tuple[bool | None, dict[str, bool]]:
    by = {d: g == "1" for d, g in zip(st["days"], st.get("gate") or "") if g != "-"}
    return by.get(st["session"]), by


def kind(r: dict, market: float) -> str:
    now, then = r["h"][0], r["h"][4]
    move = None if then is None else now - then
    if now >= market + STRONG:
        return "up" if move is not None and move >= MOVE else "fade" if move is not None and move <= -MOVE else "hold"
    if move is not None and move >= MOVE and r["b"] >= 3:
        return "start"
    return "fade" if move is not None and move <= -2 * MOVE else ""


def facts(st: dict, root: Path) -> dict:
    mk = st["share"][-1]
    p = percentile(st, root)
    on, by = gate(st)
    for r in st["sth"] + st["sec"]:
        r["k"] = kind(r, mk)
    mv = lambda r, i: None if r["h"][i] is None else r["h"][0] - r["h"][i]  # noqa: E731
    big = [r for r in st["sth"] if r["n"] >= SOLID_N]
    gain = sorted([r for r in big if (mv(r, 4) or 0) > 0 and r["b"] >= 5], key=lambda r: -mv(r, 4))
    lose = sorted([r for r in st["sth"] if r["n"] >= 10 and (mv(r, 4) or 0) < 0], key=lambda r: mv(r, 4))
    gone = sorted([r for r in st["sth"] if r["h"][12] is not None and r["h"][12] >= mk and r["h"][0] < mk / 2],
                  key=lambda r: r["h"][0] - r["h"][12])
    lead = [r for r in st["sec"] if r["n"] >= 30 and r["h"][0] > mk][:3]
    tot = st["count"]["1"][0] or 1
    top2 = sorted(st["sec"], key=lambda r: -r["b"])[:2]
    at = lambda i: st["count"]["1"][i] / st["n"][i] * 100 if st["n"][i] else None  # noqa: E731
    return {"mk": mk, "p": p, "on": on, "gate": by, "gain": gain, "lose": lose, "gone": gone, "lead": lead, "top2": top2,
            "top2_share": round(sum(r["b"] for r in top2) / tot * 100), "d5": mk - at(2), "d20": mk - at(3), "d60": mk - at(4)}


def level(p: int | None) -> str:
    return "" if p is None else "少ない" if p < 34 else "多い" if p > 66 else "ふつう"


def names(rows: list[dict], k: int = 3) -> str:
    return "、".join(r["g"] for r in rows[:k])


def reading(st: dict, f: dict) -> list[str]:
    b, n = st["count"]["1"][0], st["n"][0]
    out = [f"上昇トレンドの銘柄は{b}（全体の{f['mk']:.0f}%）。" + ("" if f["p"] is None else
           f"2015年以降では下から{f['p']}%の位置で、数としては{level(f['p'])}。")]
    a, z = f["d5"], f["d20"]
    if a >= 1 and z >= 1:
        out.append(f"5日で{_sg(a)}pt、20日で{_sg(z)}pt。強い銘柄は増えている。")
    elif a <= -1 and z <= -1:
        out.append(f"5日で{_sg(a)}pt、20日で{_sg(z)}pt。強い銘柄は減っている。")
    else:
        out.append(f"5日で{_sg(a)}pt、20日で{_sg(z)}pt。向きははっきりしない。")
    if f["lead"]:
        out.append(f"割合が高い分野は、{names(f['lead'])}。銘柄数では、{names(f['top2'], 2)}の2分野で全体の{f['top2_share']}%を占める。")
    if f["gain"] and f["lose"]:
        out.append(f"20日前から増えたテーマは、{names(f['gain'])}。減ったテーマは、{names(f['lose'])}。")
    if f["gone"]:
        out.append(f"3か月前に強かったテーマのうち、{names(f['gone'])}は全体平均の半分以下まで減った。")
    if f["on"] is False:
        out.append("指数（QQQ）は200日線の下。" + ("指数が戻る前に、個別の一部が先に上がっている形。" if z >= 1 else "指数も個別もまだ弱い。"))
    elif f["on"]:
        out.append("指数（QQQ）は200日線の上。" + ("個別も一緒に増えている。" if z >= 1 else "ただし上がっている銘柄は減っていて、上昇の中身は細っている。" if z <= -1 else ""))
    return out


# ---------------------------------------------------------------- drawing
def line_svg(st: dict, f: dict, w: int, h: int, fs: float) -> str:
    v, d = st["share"], st["days"]
    n, top = len(v), max(max(v) * 1.12, 10)
    pl, pr, pb, pt = fs * 2.6, fs * 3, fs * 1.8, 6
    X = lambda i: pl + (w - pl - pr) * i / max(n - 1, 1)  # noqa: E731
    Y = lambda x: pt + (h - pt - pb) * (1 - x / top)  # noqa: E731
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="上昇トレンド銘柄の割合の1年推移">']
    i = 0
    while i < n:                      # sessions with the index under its 200-day line
        if f["gate"].get(d[i]) is False:
            j = i
            while j + 1 < n and f["gate"].get(d[j + 1]) is False:
                j += 1
            out.append(f'<rect x="{X(i):.1f}" y="{pt}" width="{max(X(j) - X(i), 1.5):.1f}" height="{h - pt - pb:.1f}" fill="#b3362c" opacity=".1"/>')
            i = j
        i += 1
    step = 10 if top <= 45 else 20
    for t in range(0, int(top) + 1, step):
        out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="#000" opacity=".08"/>'
                   f'<text x="{pl - 5}" y="{Y(t) + fs * .35:.1f}" font-size="{fs}" fill="#6b685e" text-anchor="end">{t}</text>')
    pts = " ".join(f"{X(k):.1f},{Y(x):.1f}" for k, x in enumerate(v))
    out.append(f'<polygon points="{X(0):.1f},{Y(0):.1f} {pts} {X(n - 1):.1f},{Y(0):.1f}" fill="{COL[1]}" opacity=".16"/>'
               f'<polyline points="{pts}" fill="none" stroke="{COL[1]}" stroke-width="2" stroke-linejoin="round"/>'
               f'<circle cx="{X(n - 1):.1f}" cy="{Y(v[-1]):.1f}" r="4" fill="{COL[1]}"/>'
               f'<text x="{X(n - 1) + 7:.1f}" y="{Y(v[-1]) + fs * .35:.1f}" font-size="{fs}" font-weight="700" fill="#1c1b19">{v[-1]:.0f}%</text>')
    for k in range(1, n):
        if d[k][:7] != d[k - 1][:7] and int(d[k][5:7]) % 3 == 1:
            lab = f"{d[k][:4]}/1" if d[k][5:7] == "01" else f"{int(d[k][5:7])}月"
            out.append(f'<text x="{X(k):.1f}" y="{h - 4}" font-size="{fs}" fill="#6b685e" text-anchor="middle">{lab}</text>')
    return "".join(out) + "</svg>"


def tint(v: float | None) -> tuple[str, str]:
    """One blue ramp, 0% -> 50%+."""
    if v is None:
        return "transparent", "#8a8778"
    k = min(v / 50, 1) ** .8
    lo, hi = (239, 237, 231), (32, 78, 170)
    return "#%02x%02x%02x" % tuple(round(a + (z - a) * k) for a, z in zip(lo, hi)), "#fff" if k > .5 else "#1c1b19"


def pick(st: dict, k: int) -> list[dict]:
    """Rows for the weekly map: today's strongest and the ones that lost most, so the rotation is visible."""
    rows = [r for r in st["sth"] if r["b"] >= 3 and r["n"] >= SOLID_N][:k - k // 3]
    was = sorted((r for r in st["sth"] if r not in rows and r["h"][0] < st["share"][-1]), key=lambda r: r["h"][0] - max((x or 0) for x in r["h"]))
    return rows + sorted(was[:k - len(rows)], key=lambda r: -r["h"][0])


def heat(st: dict, k: int, cols: tuple[int, ...]) -> str:
    head = "".join(f'<th>{"今" if c == 0 else f"{c}週"}</th>' for c in cols)
    body = ""
    for r in pick(st, k):
        cells = ""
        for c in cols:
            bg, fg = tint(r["h"][c])
            cells += f'<td style="background:{bg};color:{fg}">{"—" if r["h"][c] is None else round(r["h"][c])}</td>'
        body += f'<tr><th scope="row">{_e(r["g"])}<small>{r["b"]}/{r["n"]}</small></th>{cells}</tr>'
    return f'<table class="bm-heat"><tr><th></th>{head}</tr>{body}</table>'


def bars(rows: list[dict], mk: float) -> str:
    top = max([max(r["h"][0], r["h"][4] or 0) for r in rows] + [mk, 1]) * 1.05
    out = ""
    for r in rows:
        was = r["h"][4]
        tick = "" if was is None else f'<s style="left:{was / top * 100:.1f}%"></s>'
        mv = None if was is None else r["h"][0] - was
        cls = "u" if mv is not None and mv >= MOVE else "d" if mv is not None and mv <= -MOVE else ""
        out += (f'<div class="bm-row"><span class="g">{_e(r["g"])}</span><span class="b"><i style="width:{r["h"][0] / top * 100:.1f}%"></i>{tick}</span>'
                f'<span class="p">{r["h"][0]:.0f}%</span><span class="c">{r["b"]}/{r["n"]}</span><span class="m {cls}">{_sg(mv)}</span></div>')
    return out


def stack(st: dict, on: bool | None = None) -> str:
    n = st["n"][0] or 1
    col = {**COL, 1: PALE[1]} if on is False else COL
    name = {**NAME, 1: "薄い青"} if on is False else NAME
    seg = "".join(f'<i style="width:{st["count"][str(k)][0] / n * 100:.2f}%;background:{col[k]}"></i>' for k in (1, 4, 2, 3))
    leg = "".join(f'<span><i style="background:{col[k]}"></i>{name[k]} {MEAN[k]} <b>{st["count"][str(k)][0]:,}</b></span>' for k in (1, 4, 2, 3))
    return f'<div class="bm-stack">{seg}</div><div class="bm-leg">{leg}</div>'


# ---------------------------------------------------------------- index colours
IDX_WORD = {(1, True): "上昇", (1, False): "上昇（長期はまだ下）", (4, True): "上昇側の様子見", (4, False): "上昇側の様子見（長期はまだ下）",
            (2, True): "下降側の様子見（長期も下）", (2, False): "下降側の様子見", (3, True): "下降（長期も下）", (3, False): "長期上昇の中の押し"}


def idx_card(st: dict) -> str:
    rows = st.get("idx") or []
    if not rows:
        return ""
    out = ""
    for r in rows:
        h = [(int(r["h"][i]), r["h"][i + 1] == "1") for i in range(0, len(r["h"]), 2)]
        seg, i = "", 0
        while i < len(h):
            j = i
            while j < len(h) and h[j] == h[i]:
                j += 1
            seg += f'<i style="width:{(j - i) / len(h) * 100:.3f}%;background:{(COL if h[i][1] else PALE)[h[i][0]]}"></i>'
            i = j
        c, d = r["c"], r["d"]
        ink = "#fff" if d and c != 2 else "#1c1b19"
        lev = f'<small>→ {_e(r["lev"])}</small>' if r["lev"] else ""
        gap = "200日線まで +" + f'{-r["gap"] / (100 + r["gap"]) * 100:.1f}%' if r["gap"] < 0 else "200日線より " + _sg(r["gap"], 1) + "%"
        out += (f'<div class="bm-ix"><div><b>{_e(r["s"])}{lev}</b>'
                f'<span class="pill" style="background:{(COL if d else PALE)[c]};color:{ink}">{"濃い" if d else "薄い"}{NAME[c]}</span>'
                f'<em>{r["n"]}{"日以上" if r["n"] >= DAYS else "日目"}</em></div><p>{IDX_WORD[(c, d)]}<span>{gap}</span></p>'
                f'<div class="bm-strip">{seg}</div></div>')
    leg = "".join(f'<span><i style="background:{COL[k]}"></i><i style="background:{PALE[k]}"></i>{NAME[k]}（濃い／薄い）</span>' for k in (1, 4, 2, 3))
    return card("bm-idx", "指数・レバの色", out + f'<div class="bm-leg">{leg}</div>',
                "TradingViewの「Trend Color v3」の指数・レバと同じ判定です。TQQQはQQQ、SOXLはSOXXの色で見ます。帯は過去1年。200日線はPositionsの地合いと同じ配当調整あり。"
                "濃い＝200日線と同じ向き、薄い＝逆向き。濃い赤は長期も下向きの下落、薄い赤（ローズ）は長期上昇の中の押しです。"
                "2010年以降、20日以内にTQQQが20%超下げた割合は、濃い赤の日で40%、薄い赤の日で18%。ただし濃い赤でも20日後に上がっていた割合は62%あり、"
                "「必ず下がる」ではなく大きくやられやすい場面という意味です。TQQQの売買はTQQQルール（ページ上部）で決めます。")


# ---------------------------------------------------------------- the tab
def msec(no: str, title: str, en: str, q: str) -> str:
    return (f'<div class="msec"><div class="msec-l">{no} {title}<span class="msec-en">{en}</span></div><div class="msec-q">{q}</div></div>')


def card(cid: str, title: str, body: str, note: str = "") -> str:
    return (f'<div class="card" id="{cid}"><h2>{title}</h2>{body}'
            + (f'<details class="bm-note"><summary>説明</summary>{note}</details>' if note else "") + "</div>")


def chips(st: dict) -> tuple[str, str]:
    lab = {s["t"]: s["g"] for s in st["stocks"]}
    def group(items: list[tuple[str, str, str]]) -> str:
        by: dict[str, list[str]] = {}
        for t, g, tag in items:
            by.setdefault(g, []).append(f'<span class="bm-tk" data-tkone="{_e(t)}">{_e(t)}{tag}</span>')
        rows = sorted(by.items(), key=lambda x: (-len(x[1]), x[0]))
        row = lambda g, v: f'<div class="bm-grp"><b>{_e(g)}<small>{len(v)}</small></b><span>{"".join(v)}</span></div>'  # noqa: E731
        first, rest = "".join(row(*r) for r in rows[:6]), "".join(row(*r) for r in rows[6:])
        return first + (f'<details class="bm-more"><summary>ほか{len(rows) - 6}テーマ</summary>{rest}</details>' if rest else "")
    new = group([(t, lab.get(t, "その他"), "") for t in st["new"]])
    out = group([(t, st["lab"].get(t, "その他"), f'<em style="color:{COL[k]}">{NAME[k]}</em>') for t, k in st["out"]])
    return new or "なし", out or "なし"


def stock_list(st: dict) -> str:
    by: dict[str, list[dict]] = {}
    for s in st["stocks"]:
        by.setdefault(s["g"], []).append(s)
    out, shown = "", 8
    for i, (g, v) in enumerate(sorted(by.items(), key=lambda x: (-len(x[1]), x[0]))):
        tr = "".join(f'<tr data-tkone="{_e(s["t"])}"><td>{_e(s["t"])}</td><td>{"—" if s["rs"] is None else s["rs"]}</td><td>{_sg(s["c5"], 1)}%</td>'
                     f'<td>{_sg(s["hi"], 1)}%</td><td>{s["d"]}{"+" if s["d"] >= DAYS else ""}日</td></tr>' for s in v)
        if i == shown:
            out += f'<details class="bm-more"><summary>ほか{len(by) - shown}テーマ</summary>'
        out += (f'<details class="bm-th"><summary>{_e(g)}<b>{len(v)}</b></summary>'
                f'<table><tr><th>銘柄</th><th>RS189</th><th>5日</th><th>52週高値から</th><th>青の日数</th></tr>{tr}</table></details>')
    return out + ("</details>" if len(by) > shown else "")


def section_html(st: dict, page: str, root: Path, rs: str = "") -> str:
    f = facts(st, root)
    b, n = st["count"]["1"], st["n"]
    tone = "" if f["on"] is None else ('<span class="bm-tag on">濃い青（新規OK）</span>' if f["on"] else '<span class="bm-tag">すべて薄い青（新規停止中）</span>')
    diff = "".join(f'<div><span>{k}</span><b>{_sg(b[0] - b[i])}</b></div>' for k, i in (("前日比", 1), ("5日前比", 2), ("20日前比", 3), ("60日前比", 4)))
    pos = "" if f["p"] is None else f'<div class="bm-sub">2015年以降で下から<b>{f["p"]}%</b>の位置（{level(f["p"])}）</div>'
    c1 = card("bm-sum", "青の銘柄数", f'<div class="bm-big"><b>{b[0]}</b><span>/ {n[0]:,}銘柄（{f["mk"]:.1f}%）</span>{tone}</div>{pos}'
              f'<div class="bm-kpi">{diff}</div>{stack(st, f["on"])}<div class="bm-h">青の割合・1年（%）<small>赤い帯＝QQQが200日線の下</small></div>{line_svg(st, f, 680, 230, 15)}',
              "青＝トレンドテンプレート○・週足SAR○・安値21EMAの上。黄＝その状態で安値21EMA割れ、緑＝片方だけ○、赤＝両方×。"
              "TradingViewの「Trend Color v3」の個別株と同じ判定です（どの足で開いても日足で判定。週足SARはその週の最終取引日の終値で確定）。"
              "青は、QQQが200日線の上なら濃い青（新規OK）、下なら薄い青（持ち株は継続・新規停止）。母数は株価$10以上・50日平均売買代金$20M以上。"
              "2015年からの比較は、今も上場している銘柄だけで計算しています。")
    c2 = card("bm-read", "今日の読み取り", "<ul class='bm-ul'>" + "".join(f"<li>{_e(x)}</li>" for x in reading(st, f)) + "</ul>",
              "2015〜2026年の検証では、青の割合やテーマ別の青の割合に、その後20日・60日の上げ下げを当てる力は安定して見られませんでした。"
              "予測ではなく、今どこが強く、何が増減しているかを見る表示です。売買はPositionsタブのルールで判断します。")
    c3 = card("bm-sec", "分野ごとの青の割合", bars(st["sec"], f["mk"])
              + '<div class="bm-sub">棒＝今　縦線＝20日前　右端＝20日間の増減（pt）</div>')
    cols = (12, 8, 6, 4, 3, 2, 1, 0)
    c4 = card("bm-heat", "テーマの入れ替わり", heat(st, 21, cols) + '<div class="bm-sub">数字＝テーマ内の青の割合（%）、列＝何週前か。上段は今強いテーマ、下段は最近弱くなったテーマ</div>',
              f"流動性のある銘柄が{MIN_N}以上あるテーマだけを並べています。銘柄数の少ないテーマは1銘柄で割合が大きく動くので、名前の横の「青の数／銘柄数」も見てください。")
    grp = ""
    for k, name, q in GROUPS:
        rows = [r for r in st["sth"] if r["k"] == k and r["n"] >= 10]
        if k == "fade":
            rows.sort(key=lambda r: r["h"][0] - (r["h"][4] or 0))
        body = "".join(f'<span class="bm-th2">{_e(r["g"])}<b>{r["h"][0]:.0f}%</b><small>{_sg(None if r["h"][4] is None else r["h"][0] - r["h"][4])}</small></span>' for r in rows[:12])
        grp += f'<div class="bm-kind k-{k}"><div><b>{name}</b><small>{q}</small></div><p>{body or "なし"}</p></div>'
    c5 = card("bm-kind", "テーマの状態", grp)
    new, out = chips(st)
    c6 = card("bm-new", f'新しく青になった銘柄（5日間・{len(st["new"])}）', new)
    c7 = card("bm-out", f'青から外れた銘柄（5日間・{len(st["out"])}）', out + '<div class="bm-sub">銘柄の横の文字＝今の色</div>')
    c8 = card("bm-list", f"青の銘柄一覧（{b[0]}）", stock_list(st))
    return (f'{SEC_START}<section id="{TAB_ID}"><div class="sub tab-intro" id="{TAB_ID}-intro" style="margin:2px 0 8px">上昇トレンドがそろった銘柄（<b>青</b>）の数とテーマを見て、相場の中身をつかむタブ。{_e(st["session"])}終値。</div>'
            + msec("①", "全体", "Breadth of Up-trends", "強い銘柄は増えているか、減っているか") + c1 + c2 + idx_card(st)
            + msec("②", "テーマ", "Theme Map", "強さはどこにあり、どこへ移っているか") + c3 + c4 + c5 + rs
            + msec("④" if rs else "③", "入れ替わりと銘柄", "In &amp; Out", "タップで銘柄の詳細") + c6 + c7 + c8
            + msec("⑤" if rs else "④", "投稿用", "Share", "note・X用の画像と文案") + share_html(st, f, page)
            + f"</section>{SEC_END}")


# ---------------------------------------------------------------- share card and drafts
def _held_back(page: str) -> set[str]:
    """Names on the Positions tab never go into the drafts (the picks are not public)."""
    try:
        from narrative_tab import positions_tickers
        return {t for t, _ in positions_tickers(page)}
    except Exception:
        return set()


def examples(st: dict, theme: str, hide: set[str], k: int = 2) -> list[str]:
    v = [s for s in st["stocks"] if s["g"] == theme and s["t"] not in hide]
    return [s["t"] for s in sorted(v, key=lambda s: -s["dv"])[:k]]


def headline(st: dict, f: dict) -> str:
    lead = f["gain"][0]["g"] if f["gain"] else (f["lead"][0]["g"] if f["lead"] else "")
    gone = f["gone"][0] if f["gone"] else None
    if lead and gone:
        return f"3か月前に{gone['h'][12]:.0f}%が上昇トレンドだった{gone['g']}は、いま{gone['h'][0]:.0f}%（{gone['n']}銘柄）。代わりに増えているのは{lead}です。"
    if lead:
        return f"上昇トレンドの銘柄がいちばん増えているのは{lead}です。"
    return f"上昇トレンドの銘柄は全体の{f['mk']:.0f}%です。"


def drafts(st: dict, f: dict, hide: set[str]) -> tuple[str, str]:
    y, m, d = st["session"].split("-")
    md = f"{int(m)}/{int(d)}"
    rd = reading(st, f)
    up = f["gain"][:3]
    def line(r: dict, sep: str) -> str:
        ex = examples(st, r["g"], hide)
        return (f"・{r['g']}：{r['h'][4]:.0f}%→{r['h'][0]:.0f}%（{r['b']}/{r['n']}銘柄）" + ("　例：" + sep.join(f" ${t}" for t in ex) if ex else ""))
    dn = "\n".join(f"・{r['g']}：{r['h'][4]:.0f}%→{r['h'][0]:.0f}%" for r in f["lose"][:3])
    ups = "\n".join(line(r, "") for r in up)
    x = (f"{headline(st, f)}\n\n米国株{st['n'][0]:,}銘柄を毎日同じ基準で色分けした結果です（{md}終値）。\n\n{rd[0]}\n{rd[1]}\n\n"
         f"20日前より増えたテーマ\n{ups}\n\n減ったテーマ\n{dn}\n\n{rd[-1]}\n\n"
         "上昇トレンドの数に、先の上げ下げを当てる力は過去検証では見つかっていません。予想ではなく、今どこが強いかの確認として見ています。\n\n#米国株")
    sec = "\n".join(f"・{r['g']}：{r['h'][0]:.0f}%（{r['b']}/{r['n']}銘柄、20日前は{r['h'][4]:.0f}%）" for r in st["sec"][:6] if r["h"][4] is not None)
    note = (f"【{y}/{md} 米国株】{headline(st, f)}\n\n"
            f"結論：{rd[0]}{rd[1]}\n指数だけを見ていて、個別やテーマの動きが見えにくいと感じている人向けの内容です。\n\n"
            f"■ 分野ごとの強さ\n{sec}\n\n■ 20日前より増えたテーマ\n{ups}\n\n■ 減ったテーマ\n{dn}\n\n■ 読み取り\n" + "\n".join(rd[2:])
            + "\n\n■ この数字の使い方\n上昇トレンドの銘柄の割合や、テーマ別の割合に、その後20日・60日の上げ下げを当てる力は、2015年からの検証では安定して見られませんでした。"
              "買いの合図ではなく、強さがどこにあるかの地図として使っています。\n\n売買の推奨ではありません。")
    return x, note


def card_doc(st: dict, f: dict) -> str:
    from post_cards import CSS, FIT
    b, n = st["count"]["1"], st["n"]
    rd = reading(st, f)
    y, m, d = st["session"].split("-")
    diff = "".join(f'<div><span>{k}</span><b class="{"pos" if b[0] > b[i] else "neg" if b[0] < b[i] else ""}">{_sg(b[0] - b[i])}</b></div>' for k, i in (("前日", 1), ("5日前", 2), ("20日前", 3), ("60日前", 4)))
    mv = lambda rows: "".join(f'<div class="mvr"><span>{_e(r["g"])}</span><em>{r["h"][4]:.0f}%</em><i>→</i><b>{r["h"][0]:.0f}%</b></div>' for r in rows[:6])  # noqa: E731
    css = (".bmg{display:grid;grid-template-columns:400px 1fr 560px;grid-template-rows:322px 1fr;gap:10px;flex:1;min-height:0}.t{overflow:hidden}"
           ".bm-big{display:flex;align-items:baseline;gap:8px;font-weight:700}.bm-big b{font-size:58px;line-height:1;font-family:var(--fnum);color:#2f62c9}.bm-big span{font-size:16px;color:var(--mut)}"
           ".kp{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:12px 0}.kp div{background:#fff;border:1px solid var(--line);border-radius:8px;padding:6px 8px}.kp span{display:block;font-size:12px;color:var(--mut);font-weight:700}.kp b{font-size:21px;font-family:var(--fnum)}"
           ".bm-stack{display:flex;height:20px;border-radius:5px;overflow:hidden;gap:2px;margin:12px 0 8px}.bm-stack i{display:block;height:100%}.bm-leg{display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;font-size:13px;font-weight:700}.bm-leg i{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:5px}"
           ".rd{list-style:none;display:grid;gap:9px;font-size:16px;line-height:1.55;font-weight:700}.rd li{padding-left:13px;border-left:4px solid #2f62c9}"
           ".bm-heat{width:100%;height:100%;border-collapse:separate;border-spacing:2px;font-size:14px}.bm-heat th{font-size:12px;color:var(--mut);font-weight:700;text-align:center}.bm-heat th[scope=row]{text-align:left;font-size:14px;color:var(--ink);white-space:nowrap}.bm-heat small{color:var(--mut);margin-left:6px;font-size:11.5px}"
           ".bm-heat td{text-align:center;border-radius:4px;font-family:var(--fnum);font-weight:700;width:46px}"
           ".bm-row{display:grid;grid-template-columns:232px 1fr 44px 40px;gap:8px;align-items:center;font-size:14px;font-weight:700;flex:1}.bm-row .c{display:none}.bm-row .b{position:relative;height:15px;background:var(--neubg);border-radius:4px}.bm-row .b i{display:block;height:100%;background:#2f62c9;border-radius:4px}.bm-row .b s{position:absolute;top:-3px;width:2.5px;height:21px;background:#1b1d1c}"
           ".bm-row .p,.bm-row .m{text-align:right;font-family:var(--fnum)}.bm-row .m{color:var(--mut)}.bm-row .u{color:var(--pos)}.bm-row .d{color:var(--neg)}"
           ".two{display:grid;grid-template-columns:1fr 1fr;gap:16px}.two h5{font-size:13px;margin-bottom:5px}.mvr{display:grid;grid-template-columns:1fr auto auto auto;gap:6px;font-size:14px;font-weight:700;padding:7px 0;border-bottom:1px solid var(--line)}.mvr em,.mvr i{font-style:normal;color:var(--mut);font-family:var(--fnum)}.mvr b{font-family:var(--fnum)}")
    th = lambda t, en, s="": f'<div class="th"><h4 style="font-size:16px">{t}<span class="en">{en}</span></h4><span class="s" style="font-size:12px">{s}</span></div>'  # noqa: E731
    sec_rows = [r for r in st["sec"] if r["n"] >= 30]
    idx = "" if f["on"] is None else ('<span class="state" style="color:var(--pos)">QQQ 200日線の上</span>' if f["on"] else '<span class="state" style="color:var(--neg)">QQQ 200日線の下</span>')
    left = (f'<div class="t">{th("上昇トレンドの銘柄", "Up-trend Stocks")}<div class="bm-big"><b>{b[0]}</b><span>/ {n[0]:,}（{f["mk"]:.0f}%）</span></div>'
            f'<div class="kp">{diff}</div>'
            + ("" if f["p"] is None else f'<div class="k" style="font-size:14px">2015年以降で下から <b>{f["p"]}%</b> の位置（{level(f["p"])}）</div>')
            + stack(st).replace("短期線割れ", "短期の割れ").replace("対象外", "弱い") + '</div>')
    mid = f'<div class="t">{th("割合の1年推移", "Share, 1Y", "%・赤い帯＝QQQが200日線の下")}{line_svg(st, f, 640, 262, 15)}</div>'
    right = (f'<div class="t">{th("20日間の変化", "20-day Change", "テーマ内で上昇トレンドの割合")}<div class="two"><div><h5 class="pos">増えたテーマ</h5>{mv(f["gain"])}</div>'
             f'<div><h5 class="neg">減ったテーマ</h5>{mv(f["lose"])}</div></div></div>')
    low1 = f'<div class="t">{th("読み取り", "Read")}<ul class="rd">{"".join(f"<li>{_e(x)}</li>" for x in rd)}</ul></div>'
    low2 = f'<div class="t">{th("分野ごとの割合", "By Sector", "縦線＝20日前・右端＝増減pt")}{bars(sec_rows, f["mk"])}</div>'
    low3 = f'<div class="t">{th("テーマの入れ替わり", "Theme Rotation", "上昇トレンドの割合（%）・列＝何週前か")}{heat(st, 18, (12, 8, 4, 2, 1, 0))}</div>'
    return (f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"/><meta content="width=device-width,initial-scale=1" name="viewport"/>'
            f'<title>上昇トレンド銘柄の地図</title><style>{CSS}{css}</style></head><body><div class="stage"><div class="scaler" id="scaler"><div class="card">'
            f'<div class="hd"><span class="bar"></span><h1>上昇トレンド銘柄の地図<small>Up-trend Map</small></h1>{idx}<span class="date num">米国 {y}-{m}-{d} 終値</span></div>'
            f'<div class="bmg">{left}{mid}{right}{low1}{low2}{low3}</div>'
            '<div class="foot">流動性のある米国株を毎日同じ基準で分類（条件は非公開）。先の値動きの予測ではありません。売買の推奨ではありません。</div>'
            f'</div></div></div>{FIT}</body></html>')


def share_html(st: dict, f: dict, page: str) -> str:
    x, note = drafts(st, f, _held_back(page))
    doc = card_doc(st, f)
    box = lambda i, t, v: (f'<details class="bm-draft"><summary>{t}</summary><textarea id="bm-d{i}" readonly>{_e(v)}</textarea>'  # noqa: E731
                           f'<button type="button" class="bm-copy" data-for="bm-d{i}">コピー</button></details>')
    js = ("<script>(function(){document.querySelectorAll('.bm-copy').forEach(function(b){b.addEventListener('click',function(){"
          "var t=document.getElementById(b.dataset.for);(navigator.clipboard?navigator.clipboard.writeText(t.value):Promise.reject())"
          ".then(function(){},function(){t.select();document.execCommand('copy');});b.textContent='コピーしました';"
          "setTimeout(function(){b.textContent='コピー';},1500);});});})();</script>")
    return ('<div class="postwrap"><button class="pfsbtn" onclick="pfs(this,1)">⛶ 全画面表示</button>'
            f'<iframe class="postframe" srcdoc="{_e(doc)}"></iframe><button class="pfsclose" onclick="pfs(this,0)">✕</button></div>'
            + box(1, "X用の下書き", x) + box(2, "note用の下書き", note)
            + '<div class="bm-sub">Positionsタブに出ている銘柄は、下書きの例から自動で外しています。</div>' + js)


STYLE = f"""<style id="{STYLE_ID}">
#t-blue .bm-big{{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 8px}}#t-blue .bm-big b{{font-size:40px;line-height:1;color:{COL[1]};font-variant-numeric:tabular-nums}}#t-blue .bm-big span{{font-size:13px;color:var(--ds-ink-2,#46443d)}}
#t-blue .bm-tag{{font-size:12px!important;font-weight:700;border-radius:999px;padding:3px 10px;background:#e3eaf6;color:#23508f!important}}#t-blue .bm-tag.on{{background:{COL[1]};color:#fff!important}}
#t-blue .bm-sub{{font-size:12px;color:var(--ds-muted,#6b685e);margin:6px 0;line-height:1.5}}#t-blue .bm-sub b{{color:var(--ds-ink,#1c1b19)}}
#t-blue .bm-kpi{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:8px 0 10px}}#t-blue .bm-kpi div{{background:var(--ds-inset,#efede7);border-radius:8px;padding:6px 8px}}#t-blue .bm-kpi span{{display:block;font-size:11px;color:var(--ds-muted,#6b685e)}}#t-blue .bm-kpi b{{font-size:17px;font-variant-numeric:tabular-nums}}
#t-blue .bm-stack{{display:flex;gap:2px;height:16px;border-radius:5px;overflow:hidden}}#t-blue .bm-stack i{{display:block;height:100%}}
#t-blue .bm-leg{{display:grid;grid-template-columns:1fr 1fr;gap:3px 10px;font-size:12px;margin:7px 0 4px}}#t-blue .bm-leg i{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}}
#t-blue .bm-ix{{border-top:1px solid var(--ds-line,#dedbd2);padding:9px 0}}#t-blue .bm-ix:first-of-type{{border-top:0}}#t-blue .bm-ix>div:first-child{{display:flex;align-items:center;gap:8px}}#t-blue .bm-ix b{{font-size:15px;min-width:6.6em}}#t-blue .bm-ix b small{{font-size:12px;font-weight:600;color:var(--ds-muted,#6b685e);margin-left:5px}}
#t-blue .bm-ix .pill{{font-size:12.5px;font-weight:700;border-radius:6px;padding:2px 10px}}#t-blue .bm-ix em{{font-style:normal;font-size:12px;color:var(--ds-muted,#6b685e);margin-left:auto}}#t-blue .bm-ix p{{display:flex;justify-content:space-between;margin:5px 0;font-size:12.5px}}#t-blue .bm-ix p span{{color:var(--ds-muted,#6b685e);font-variant-numeric:tabular-nums}}
#t-blue .bm-strip{{display:flex;height:12px;border-radius:3px;overflow:hidden}}#t-blue .bm-strip i{{display:block;height:100%}}
#t-blue .bm-h{{font-size:13px;font-weight:700;margin:12px 0 4px}}#t-blue .bm-h small{{font-weight:400;color:var(--ds-muted,#6b685e);margin-left:8px;font-size:11.5px}}
#t-blue .bm-ul{{margin:0;padding-left:1.1em;display:grid;gap:7px;font-size:14px;line-height:1.6}}
#t-blue .bm-row{{display:grid;grid-template-columns:minmax(0,9.5em) 1fr 2.6em 3.6em 2.2em;gap:6px;align-items:center;font-size:12px;padding:4px 0;font-variant-numeric:tabular-nums}}#t-blue .bm-row .g{{line-height:1.3;overflow-wrap:anywhere}}
#t-blue .bm-row .b{{position:relative;height:10px;background:#e4e2db;border-radius:3px}}#t-blue .bm-row .b i{{display:block;height:100%;background:{COL[1]};border-radius:3px}}#t-blue .bm-row .b s{{position:absolute;top:-3px;width:2px;height:16px;background:#1c1b19}}
#t-blue .bm-row .p,#t-blue .bm-row .c,#t-blue .bm-row .m{{text-align:right}}#t-blue .bm-row .p{{font-weight:700}}#t-blue .bm-row .c,#t-blue .bm-row .m{{color:var(--ds-muted,#6b685e)}}#t-blue .bm-row .m.u{{color:var(--ds-up,#17703f);font-weight:700}}#t-blue .bm-row .m.d{{color:var(--ds-down,#b3362c);font-weight:700}}
#t-blue .bm-heat{{width:100%;border-collapse:separate;border-spacing:2px;table-layout:fixed;font-size:11.5px;font-variant-numeric:tabular-nums}}#t-blue .bm-heat th{{font-size:10px;font-weight:600;color:var(--ds-muted,#6b685e);text-align:center;padding:0;white-space:nowrap;background:none;border:0}}
#t-blue .bm-heat th:first-child{{width:33%}}#t-blue .bm-heat th[scope=row]{{text-align:left;font-size:11.5px;color:var(--ds-ink,#1c1b19);white-space:normal;line-height:1.2}}#t-blue .bm-heat th small{{display:block;font-size:10px;color:var(--ds-muted,#6b685e);font-weight:400}}#t-blue .bm-heat td{{text-align:center;border-radius:3px;padding:5px 0;border:0}}
#t-blue .bm-kind{{border-top:1px solid var(--ds-line,#dedbd2);padding:8px 0}}#t-blue .bm-kind:first-of-type{{border-top:0}}#t-blue .bm-kind small{{color:var(--ds-muted,#6b685e);margin-left:6px;font-size:11.5px}}#t-blue .bm-kind p{{margin:5px 0 0;display:flex;flex-wrap:wrap;gap:5px;font-size:12px}}
#t-blue .bm-th2{{background:var(--ds-inset,#efede7);border-radius:6px;padding:3px 8px}}#t-blue .bm-th2 b{{margin-left:5px}}#t-blue .bm-kind .bm-th2 small{{margin-left:4px;font-size:11px}}#t-blue .k-up .bm-th2 small,#t-blue .k-start .bm-th2 small{{color:var(--ds-up,#17703f)}}#t-blue .k-fade .bm-th2 small{{color:var(--ds-down,#b3362c)}}
#t-blue .bm-grp{{display:grid;grid-template-columns:minmax(0,8.5em) 1fr;gap:8px;border-top:1px solid var(--ds-line,#dedbd2);padding:6px 0;font-size:12px}}#t-blue .bm-grp small{{color:var(--ds-muted,#6b685e);margin-left:5px;font-weight:400}}#t-blue .bm-grp>span{{display:flex;flex-wrap:wrap;gap:5px}}
#t-blue .bm-tk{{background:var(--ds-inset,#efede7);border-radius:6px;padding:3px 7px;font-weight:600;cursor:pointer}}#t-blue .bm-tk em{{font-style:normal;font-size:10.5px;margin-left:4px}}
#t-blue .bm-th{{border-top:1px solid var(--ds-line,#dedbd2)}}#t-blue .bm-th summary{{font-size:13px;font-weight:600;padding:8px 0;cursor:pointer}}#t-blue .bm-th summary b{{margin-left:8px;color:{COL[1]}}}#t-blue .bm-th table{{width:100%;border-collapse:collapse;font-size:12px;font-variant-numeric:tabular-nums}}#t-blue .bm-th td,#t-blue .bm-th th{{text-align:right;padding:5px 3px;border-bottom:1px solid var(--ds-line,#dedbd2);white-space:nowrap}}#t-blue .bm-th td:first-child,#t-blue .bm-th th:first-child{{text-align:left;font-weight:700}}#t-blue .bm-th th{{font-size:10.5px;color:var(--ds-muted,#6b685e);font-weight:600}}#t-blue .bm-th tr[data-tkone]{{cursor:pointer}}
#t-blue .bm-note,#t-blue .bm-more{{font-size:12px;line-height:1.6;color:var(--ds-ink-2,#46443d);margin-top:8px}}#t-blue .bm-note summary,#t-blue .bm-more summary{{cursor:pointer;color:var(--ds-muted,#6b685e);font-weight:700}}
#t-blue .bm-draft{{margin:8px 0}}#t-blue .bm-draft summary{{font-size:13px;font-weight:700;cursor:pointer}}#t-blue .bm-draft textarea{{width:100%;min-height:220px;margin-top:6px;font-size:13px;line-height:1.6;padding:8px;border-radius:8px;border:1px solid var(--ds-line,#dedbd2);background:#fff;color:#1c1b19;box-sizing:border-box}}
#t-blue .bm-copy{{margin-top:6px;font-size:13px;font-weight:700;padding:8px 14px;border-radius:8px;border:1px solid var(--ds-line,#dedbd2);background:#fff;color:#1c1b19}}
</style>"""
STATE_RE = re.compile(rf'<script id="{STATE_ID}" type="application/json">(.*?)</script>', re.S)
STYLE_RE = re.compile(rf'<style id="{STYLE_ID}">.*?</style>', re.S)


def embedded_state(text: str) -> dict | None:
    m = STATE_RE.search(text)
    try:
        return json.loads(m.group(1).replace("<\\/", "</")) if m else None
    except ValueError:
        return None


def _strip(text: str, a: str, b: str) -> str:
    return re.sub(re.escape(a) + r".*?" + re.escape(b), "", text, flags=re.S)


def apply(text: str, root: Path, state: dict | None = None) -> str:
    st = state or embedded_state(text)
    seed = _json(root / SEED)
    if state is None and seed and (not st or seed.get("session", "") >= st.get("session", "")):
        st = seed
    if not st or not st.get("share"):
        return text
    footer = next((x for x in ("<footer class='disc'>", '<footer class="disc">') if x in text), None)
    if footer is None or "</nav>" not in text:
        print("blue map: page anchors not found; tab not inserted", flush=True)
        return text
    raw = json.dumps(st, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = STYLE_RE.sub("", _strip(_strip(text, NAV_START, NAV_END), SEC_START, SEC_END))
    rs, css = "", ""
    try:  # ③ RS線の更新: its own state, never blocks the tab
        import rsline_map
        rs, css = rsline_map.section(rsline_map.current(text, root), out, root), rsline_map.STYLE
    except Exception as exc:
        print(f"blue map: RS line section skipped: {exc!r}", flush=True)
    body = section_html(json.loads(json.dumps(st)), out, root, rs).replace(
        f"</section>{SEC_END}", f'<script id="{STATE_ID}" type="application/json">{raw}</script></section>{SEC_END}')
    nav = f'{NAV_START}<a class="tabx" href="#{TAB_ID}" onclick="tab(\'{TAB_ID}\',this);return false;">青の地図</a>{NAV_END}'
    m = re.search(r'<a class="tabx"[^>]*href="#t-themes"[^>]*>.*?</a>', out, re.S)
    at = m.end() if m else out.find("</nav>")
    out = out[:at] + nav + out[at:]
    out = out.replace(footer, body + footer, 1)
    return out.replace("</head>", STYLE.replace("</style>", css + "</style>") + "</head>", 1)


def rerender(text: str, root: Path) -> str:
    return apply(text, root)


def run(text: str, frame: pd.DataFrame, root: Path, session: str) -> str:
    from rule_refresh import page_det
    st = compute(frame, page_det(text), session)
    if st is None:
        print("blue map: not enough history for the session; keeping the stored tab", flush=True)
        return apply(text, root)
    st["gate"] = gate_line(st["days"], root)
    try:  # RS線の更新 (section ③): state and ledger; the rest of the tab does not depend on it
        import rsline_map
        rsline_map.run(frame, page_det(text), root, session, st["days"], st["gate"])
    except Exception as exc:
        print(f"RS line map skipped: {exc!r}", flush=True)
    try:
        import decline_anatomy
        import index_color
        st["idx"] = index_color.compute(root, session, decline_anatomy.load_market(root))
    except Exception as exc:  # the rest of the tab does not depend on it
        print(f"blue map: index colours skipped: {exc!r}", flush=True)
    try:
        (root / SEED).write_text(json.dumps(st, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    except OSError as exc:
        print(f"blue map: seed not written: {exc!r}", flush=True)
    print(f"blue map: {st['count']['1'][0]}/{st['n'][0]} up-trend stocks", flush=True)
    return apply(text, root, st)
