"""RS線の更新 (first half of the RS tab, display only): which stocks and themes set a new high against SPY.

RS line = close / SPY close; an update = the RS line at its 252-session high.  Counted among liquid names (close >= $10,
50-day average dollar volume >= $20M, a full year of history).  RS21 / RS63 / RS189 = percentile of the 21 / 63 / 189-session
return among the same names.

It is a map, not an entry signal.  Local study (research/rsline-map-2026-12, 2014-2026, current listings): updates made while
QQQ was more than 10% under its high did not lead afterwards, neither did the sectors with the most updates, and the share of
updating names said almost nothing about QQQ.  Never changes MC57, the swing rules or publication logic.

State: seed/rsline-map-state.json (also embedded in the page).  seed/rsline-map-history.json: daily share since 2014.
track-record/rsline-reopen.json: on the session QQQ is back over its 200-day line after a stop, the strong names that kept
updating during the stop are frozen next to the strong names that did not, and both are followed for 20 / 60 / 120 sessions.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

STATE_ID, STYLE_ID, BOX_ID, TAB_ID = "rsline-map-state", "rsline-map-style", "rs-lines", "t-rs"
MARKS = ("<!-- rs-lines-head -->", "<!-- /rs-lines-head -->"), ("<!-- rs-lines -->", "<!-- /rs-lines -->")
SEED, HISTORY = "seed/rsline-map-state.json", "seed/rsline-map-history.json"
LEDGER = "track-record/rsline-reopen.json"
CHART, CHART_BARS = "chart-data/rsline.json", 260   # the tapped chart: SPY closes, update days, Trend Color v3 background
WINDOW, RECENT, NEAR = 252, 5, .03
PERIODS = (21, 63, 189)
SPANS = (60, 20, 5, 1)
MIN_PRICE, MIN_DV = 10.0, 20e6
MIN_SEC, MIN_STH = 20, 5
SMALL, ALL = "その他の小分類", "この分野の銘柄"
STRONG, KEEP_DAYS = 80, 40            # RS189 of the 粘った銘柄 / sessions looked back for an update
OFF_OF, OFF_MIN = 20, 15              # a reopening = first session over the line after 15 of 20 under it
HORIZONS = (20, 60, 120)
SECTORS = "seed/sector-map.json"      # Yahoo sectors, as in the study (the site's own 大分類 mix both sides)
ATTACK = ("Technology", "Consumer Cyclical", "Communication Services", "Industrials", "Basic Materials")
DEFENCE = ("Utilities", "Consumer Defensive", "Healthcare", "Real Estate")
BAL_CUT = (-.1, 3.8)                  # thirds of 2014-2026 (points): 守り優勢 at or under / 攻め優勢 over
BAL_FALL = {"守り優勢": 35, "中間": 25, "攻め優勢": 13}    # % of days followed by QQQ -8% within 60 sessions
STAGE = 60, 20                        # sessions after a reopening / a stop that the study separated
STATE_RE = re.compile(rf'<script id="{STATE_ID}" type="application/json">(.*?)</script>', re.S)


def _e(s) -> str:
    return html.escape(str(s), quote=True)


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- compute (daily refresh)
def spy_line(root: Path) -> pd.Series | None:
    import rsline_lead
    s = rsline_lead.spy_close(root)
    if s is not None and len(s) >= 2 * WINDOW:
        return s
    d = _json(root / "market-history" / "indices-10y.json")
    v = (d.get("series") or {}).get("SPY")
    if v and len(v) == len(d.get("dates") or []):
        h = pd.Series(pd.to_numeric(pd.Series(v), errors="coerce").to_numpy(), index=pd.to_datetime(d["dates"])).dropna()
        return h if s is None or len(h) > len(s) else s
    return s


def panel(frame: pd.DataFrame, spy: pd.Series, tickers=None) -> dict[str, pd.DataFrame]:
    f = frame if tickers is None else frame[frame["ticker"].isin(tickers)]
    f = f.dropna(subset=["close"]).drop_duplicates(["date", "ticker"], keep="last")
    c, h, v = (f.pivot(index="date", columns="ticker", values=k).sort_index() for k in ("close", "high", "volume"))
    c = c.where(c > 0)
    dv = (c * v).rolling(50, min_periods=40).mean()
    rsl = c.div(spy.reindex(c.index), axis=0)
    top = rsl.rolling(WINDOW, min_periods=WINDOW).max()
    liquid = (c >= MIN_PRICE) & (dv >= MIN_DV) & top.notna()
    s50, s150, s200 = (c.rolling(n).mean() for n in (50, 150, 200))
    tt = (c > s50) & (s50 > s150) & (s150 > s200) & (s200 > s200.shift(20)) & (c >= .75 * h.rolling(WINDOW, min_periods=200).max())
    return {"c": c, "liquid": liquid, "new": (rsl >= top) & top.notna(), "gap": rsl / top - 1, "tt": tt,
            "hi": c / c.rolling(WINDOW, min_periods=200).max() - 1}


def rank(p: dict, n: int, i: int = -1) -> pd.Series:
    c = p["c"]
    i = len(c) + i if i < 0 else i
    if i < n:
        return pd.Series(np.nan, index=c.columns)
    return (c.iloc[i] / c.iloc[i - n] - 1).where(p["liquid"].iloc[i]).rank(pct=True) * 100


def strong_groups(p: dict, i: int) -> tuple[list[str], list[str]]:
    """Strong names (trend template, RS189 80+) on session i: updated within KEEP_DAYS / did not."""
    r = rank(p, 189, i)
    s = p["liquid"].iloc[i] & p["tt"].iloc[i] & (r >= STRONG)
    kept = p["new"].iloc[max(0, i - KEEP_DAYS + 1):i + 1].any()
    order = r[s].sort_values(ascending=False).index
    return [t for t in order if kept[t]], [t for t in order if not kept[t]]


def reopenings(days: list[str], gate: str) -> list[str]:
    return [days[i] for i in range(OFF_OF, len(days))
            if gate[i] == "1" and gate[i - 1] == "0" and gate[i - OFF_OF:i].count("0") >= OFF_MIN]


def follow(led: dict, p: dict, days: list[str], gate: str) -> dict:
    """Freeze a reopening seen in the last sessions once; fill each horizon once it is complete."""
    idx = [str(d.date()) for d in p["c"].index]
    for day in reopenings(days, gate):
        if day in idx[-RECENT:] and day not in led["events"]:
            i = idx.index(day)
            kept, none = strong_groups(p, i)
            led["events"][day] = {"kept": kept, "none": none, "all": sorted(p["liquid"].columns[p["liquid"].iloc[i]]), "ret": {}}
    for day, ev in led["events"].items():
        for h in HORIZONS:
            i = idx.index(day) if day in idx else None
            if str(h) in ev["ret"] or i is None or i + h >= len(idx):
                continue
            r = (p["c"].iloc[i + h] / p["c"].iloc[i] - 1) * 100
            m = lambda k: (lambda x: None if x.empty else round(float(x.mean()), 2))(r.reindex(ev[k]).dropna())  # noqa: E731
            ev["ret"][str(h)] = {k: m(k) for k in ("kept", "none", "all")}
    return led


def balance(n5: pd.DataFrame, liquid: pd.DataFrame, sectors: dict[str, str]) -> pd.Series:
    """Update share of the attacking sectors minus that of the defensive ones, points, 5-session mean."""
    lab = pd.Series(sectors).reindex(n5.columns)
    def rate(names: tuple) -> pd.Series:
        k = lab.isin(names).to_numpy()
        n = liquid.loc[:, k].sum(axis=1)
        return n5.loc[:, k].sum(axis=1) / n.where(n >= MIN_SEC) * 100
    return (rate(ATTACK) - rate(DEFENCE)).rolling(5).mean()


def side(v: float) -> str:
    return "守り優勢" if v <= BAL_CUT[0] else "攻め優勢" if v > BAL_CUT[1] else "中間"


def gate_age(days: list[str], gate: str) -> tuple[bool, int, bool] | None:
    """(over the 200-day line, sessions in this state, True when it began before the stored days)."""
    if not gate or gate[-1] == "-":
        return None
    n = len(gate) - len(gate.rstrip(gate[-1]))
    return gate[-1] == "1", n, n == len(gate) or gate[-n - 1] == "-"


def compute(frame: pd.DataFrame, det: dict, spy: pd.Series | None, session: str, days: list[str], gate: str,
            sectors: dict[str, str] | None = None) -> tuple[dict | None, dict | None]:
    if spy is None or spy.empty or str(spy.index[-1].date()) < session:
        return None, None
    p = panel(frame, spy, list(det))
    c = p["c"]
    if len(c) < WINDOW + RECENT or str(c.index[-1].date()) != session:
        return None, None
    liq, new = p["liquid"], p["new"]
    now = liq.iloc[-1]
    n5 = new.rolling(RECENT, min_periods=1).max().astype(bool) & liq
    cnt = liq.sum(axis=1)
    share = (n5.sum(axis=1) / cnt.where(cnt > 0) * 100).round(2)
    share = share[cnt >= max(cnt.iloc[-1] / 2, 1)].iloc[-WINDOW:]
    cols = list(now.index[now])
    sec = {t: re.sub(r"^\d+\.\s*", "", str(det[t].get("sec") or "")).strip() or "その他" for t in cols}
    sth = {t: str(det[t].get("sth") or "").strip() or "その他" for t in cols}
    hit = {k: new[cols].iloc[-k:].any() for k in SPANS}

    def rows(members: list[str], label: dict, least: int) -> list[dict]:
        by: dict[str, list[str]] = {}
        for t in members:
            by.setdefault(label[t], []).append(t)
        out = [{"g": g, "n": len(v), "u": [int(hit[k][v].sum()) for k in SPANS]} for g, v in by.items() if len(v) >= least and g != "その他"]
        return sorted(out, key=lambda r: (-r["u"][2] / r["n"], -r["u"][1] / r["n"], r["g"]))

    rs = {n: rank(p, n) for n in PERIODS}
    look = new[cols].iloc[-SPANS[0]:].to_numpy()[::-1]
    age = {t: int(look[:, j].argmax()) if look[:, j].any() else None for j, t in enumerate(cols)}    # sessions since the last update

    def members(names: list[str]) -> list[list]:
        m = [[t, age[t], None if pd.isna(rs[63][t]) else int(round(rs[63][t]))] for t in names]
        return sorted(m, key=lambda x: (99 if x[1] is None else x[1], -(x[2] or 0), x[0]))

    groups = rows(cols, sec, MIN_STH)
    for r in groups:
        mine = [t for t in cols if sec[t] == r["g"]]
        r["sub"] = rows(mine, sth, MIN_STH)
        for s in r["sub"]:
            s["m"] = members([t for t in mine if sth[t] == s["g"]])
        seen = {s["g"] for s in r["sub"]}
        rest = [t for t in mine if sth[t] not in seen]
        if rest:                          # every name of the group can be reached
            r["sub"].append({"g": SMALL if seen else ALL, "n": len(rest), "u": [int(hit[k][rest].sum()) for k in SPANS], "m": members(rest)})
    back = {t: int(np.argmax(new[t].to_numpy()[::-1][:RECENT])) for t in cols if hit[RECENT][t]}
    num = lambda x: None if pd.isna(x) else int(round(x))  # noqa: E731
    item = lambda t: {"t": t, "g": sth[t], "rs": [num(rs[n][t]) for n in PERIODS],  # noqa: E731
                      "hi": round(float(p["hi"][t].iloc[-1]) * 100, 1), "d60": int(new[t].iloc[-60:].sum())}
    order = lambda r: (-(r["rs"][1] or 0), r["t"])  # noqa: E731
    stocks = sorted(({**item(t), "b": b} for t, b in back.items()), key=order)
    on = gate[-1:] == "1" if gate and days and days[-1] == session and gate[-1] != "-" else None
    kept = [item(t) for t in strong_groups(p, len(c) - 1)[0]] if on is False else []
    kept.sort(key=lambda r: (-r["d60"], -(r["rs"][2] or 0), r["t"]))
    st = {"session": session, "n": int(now.sum()), "today": int(hit[1].sum()), "near": int(((p["gap"].iloc[-1] >= -NEAR) & now).sum()),
          "days": [str(d.date()) for d in share.index], "share": share.tolist(), "sec": groups, "stocks": stocks, "kept": kept,
          "on": on, "gate": dict(zip(days, gate)),
          "gap": {t: round(float(p["gap"][t].iloc[-1]) * 100, 1) for t in cols if p["gap"][t].iloc[-1] >= -NEAR}}
    if sectors:
        b = balance(n5, liq, sectors).reindex(share.index)
        if pd.notna(b.iloc[-1]):
            st["bal"] = [None if pd.isna(x) else round(float(x), 2) for x in b]
    return st, p


def chart_data(frame: pd.DataFrame, p: dict, spy: pd.Series, session: str, days: list[str], gate: str) -> dict:
    """What the tapped chart cannot work out from its 260 bars: the days the RS line was at its 252-session high (needs
    the year before), today's high of the RS line, and the background of Trend Color v3 (1 blue 4 green 2 yellow 3 red)."""
    import blue_map
    idx = p["c"].index[-CHART_BARS:]
    k = {d: g for d, g in zip(days, gate)}
    dates = [str(d.date()) for d in idx]
    sp = spy.reindex(idx)
    st = blue_map.states(frame, list(p["c"].columns), CHART_BARS)[0].reindex(idx)
    top = p["c"].iloc[-1] / sp.iloc[-1] / (1 + p["gap"].iloc[-1])
    new = p["new"].iloc[-CHART_BARS:]
    out = {}
    for t in p["c"].columns:
        d = {"m": np.flatnonzero(new[t].to_numpy()).tolist()}
        if pd.notna(top[t]):
            d["x"] = float(f"{top[t]:.6g}")
        if t in st.columns and st[t].notna().any():
            d["b"] = "".join("-" if pd.isna(x) else str(int(x)) for x in st[t])
        if len(d) > 1:
            out[t] = d
    return {"schema": "rsline-chart.1", "session": session, "dates": dates, "spy": [None if pd.isna(x) else round(float(x), 4) for x in sp],
            "gate": "".join(k.get(d, "-") for d in dates), "t": out}


# ---------------------------------------------------------------- reading
def percentile(st: dict, root: Path) -> float | None:
    h = _json(root / HISTORY)
    vals = list(h.get("share") or []) + [v for d, v in zip(st["days"], st["share"]) if d > str(h.get("end") or "9999")]
    return round(sum(v < st["share"][-1] for v in vals) / len(vals) * 100, 1) if len(vals) > 500 else None


def top(st: dict, k: int, least: int = 1) -> list[dict]:
    r = [x for x in st["sec"] if x["n"] >= MIN_SEC and x["u"][k] >= least]
    return sorted(r, key=lambda x: -x["u"][k] / x["n"])[:2]


def reading(st: dict, p: float | None) -> list[str]:
    five = len(st["stocks"])
    pos = "" if p is None else "2014年以降で最も少ない。" if p == 0 else "2014年以降で下から1%以内の少なさ。" if p <= 1 else f"2014年以降で下から{p:.0f}%の位置。"
    out = [f"RS線を5営業日以内に更新したのは{five}銘柄（{st['share'][-1]:.1f}%）。{pos}"]
    name = lambda rows, k: "、".join(f"{r['g']}（{r['u'][k]}/{r['n']}）" for r in rows)  # noqa: E731
    old = top(st, 0, 3)
    new = [r for r in top(st, 2, 3) if r["u"][2] / r["n"] * 100 >= 2 * st["share"][-1]]
    if old:
        out.append(f"過去60日で更新した割合が高い分野は、{name(old, 0)}。")
    if new:
        tail = "" if not old else "60日で見た顔ぶれと同じ分野が続いている。" if new[0]["g"] in {r["g"] for r in old} else "60日で見た顔ぶれから入れ替わっている。"
        out.append(f"直近5日は、{name(new, 2)}。{tail}")
    else:
        out.append("直近5日は、まとまって更新した分野がない。")
    return out


# ---------------------------------------------------------------- drawing
def marks(page: str) -> dict[str, str]:
    """Overlap with the site's own lists (本命 / 次の候補 on Positions, RSライン先行 on Setups)."""
    out: dict[str, str] = {}
    m = re.search(r'id="rsline-lead">.*?data-tk="([^"]*)"', page, re.S)
    lead = page.find('id="rsline-lead"')
    if m and lead >= 0 and "RSライン先行" in m.group(0)[:200]:
        out.update({t: "RS先行" for t in m.group(1).split(",") if t})
    a = page.find('id="mc57-swing-screener"')
    if a >= 0:
        for s in re.finditer(r'<div class="sw-sec[^"]*"><span>([^<（]+)(.*?)(?=<div class="sw-sec|<details|$)', page[a:a + 60000], re.S):
            tag = {"本命": "本命", "まだ入れる": "本命", "次の候補": "次の候補"}.get(s.group(1).strip())
            b = re.search(r'data-tk="([^"]*)"', s.group(2)) if tag else None
            for t in (b.group(1).split(",") if b else []):
                if t and out.get(t) != "本命":
                    out[t] = tag
    return out


def _copy(rows: list[dict]) -> str:
    tk = ",".join(r["t"] for r in rows)
    return f'<button class="cp" data-tk="{_e(tk)}" onclick="copyTk(event,this)">コピー <span class="n">{len(rows)}</span></button>' if rows else ""


def table(rows: list[dict], mk: dict[str, str], last: str, first: int = 20) -> str:
    def tr(r: dict) -> str:
        tag = f'<em>{mk[r["t"]]}</em>' if r["t"] in mk else ""
        rs = "".join(f'<td class="{"s" if (x or 0) >= 80 else "w" if x is not None and x < 50 else ""}">{"—" if x is None else x}</td>' for x in r["rs"])
        end = f'{r["d60"]}日' if last == "d60" else "今日" if r["b"] == 0 else f'{r["b"]}日前'
        hi = "高値" if r["hi"] > -.05 else f'{r["hi"]:.1f}%'.replace("-", "−")
        return (f'<tr data-tkone="{_e(r["t"])}"><td>{_e(r["t"])}{tag}<small>{_e(r["g"])}</small></td>{rs}<td>{hi}</td><td>{end}</td></tr>')
    if not rows:
        return '<div class="bm-sub">該当なし</div>'
    head = ('<tr><th>銘柄</th><th>RS21</th><th>RS63</th><th>RS189</th><th>株価</th>'
            f'<th>{"60日で" if last == "d60" else "更新"}</th></tr>')
    wrap = lambda v: f'<table class="rm-t">{head}{"".join(tr(r) for r in v)}</table>'  # noqa: E731
    more = f'<details class="bm-more"><summary>ほか{len(rows) - first}銘柄</summary>{wrap(rows[first:])}</details>' if len(rows) > first else ""
    return wrap(rows[:first]) + more


def names_html(m: list[list]) -> str:
    """The names of one 小分類 by the session of their last update (number = RS63)."""
    out = ""
    for lab, lo, hi in (("今日", 0, 0), ("5日以内", 1, 4), ("20日以内", 5, 19), ("60日以内", 20, 59), ("60日更新なし", None, None)):
        g = [x for x in m if (x[1] is None if lo is None else x[1] is not None and lo <= x[1] <= hi)]
        if g:
            chips = "".join(f'<span class="rm-n" data-tkone="{_e(t)}">{_e(t)}<em>{"—" if r is None else r}</em></span>' for t, _, r in g)
            out += f'<div class="rm-g"><b>{lab}<small>{len(g)}銘柄</small></b><p>{chips}</p></div>'
    return f'<div class="rm-m"><div class="rm-mh"><span>最後に更新した時期・数字はRS63</span>{_copy([{"t": x[0]} for x in m])}</div>{out}</div>'


def flow(st: dict, tint) -> str:
    def cells(r: dict) -> str:
        out = ""
        for u in r["u"]:
            v = u / r["n"] * 100
            bg, fg = tint(v)
            pct = f"{v:.1f}" if 0 < v < 1 else f"{v:.0f}"
            out += f'<i style="background:{bg};color:{fg}">{pct}<u>%</u><small>{u}銘柄</small></i>'
        return out
    row = lambda r: f'<div class="rm-f"><span>{_e(r["g"])}<small>全{r["n"]}銘柄</small></span>{cells(r)}</div>'  # noqa: E731
    sub = lambda x: (f'<details class="rm-sth"><summary>{row(x)}</summary>{names_html(x["m"])}</details>' if x.get("m") else row(x))  # noqa: E731
    body = "".join(f'<details class="rm-sec"><summary>{row(r)}</summary>{"".join(sub(x) for x in r["sub"])}</details>' for r in st["sec"])
    return f'<div class="rm-f rm-h"><span>タップで小分類→銘柄</span><b>60日</b><b>20日</b><b>5日</b><b>今日</b></div>{body}'


def reopen_html(led: dict) -> str:
    ev = led.get("events") or {}
    if not ev:
        return '<div class="rm-rec">成績：再開の日に一覧を固定し、更新がなかった強い銘柄と20・60・120日後を比べます。記録はまだありません。</div>'
    f = lambda v: "—" if v is None else f"{v:+.1f}%".replace("-", "−")  # noqa: E731
    out = ""
    for day in sorted(ev, reverse=True)[:4]:
        r = ev[day]["ret"]
        res = "／".join(f'{h}日後 粘った{f(r[str(h)]["kept"])}・更新なし{f(r[str(h)]["none"])}・全体{f(r[str(h)]["all"])}' for h in HORIZONS if str(h) in r)
        out += f'<div class="rm-rec"><b>{_e(day)}再開</b>（粘った{len(ev[day]["kept"])}・更新なし{len(ev[day]["none"])}）{res or "20日後を待っています"}</div>'
    return out


def bal_svg(v: list, days: list[str], gate: dict[str, bool], w: int = 680, h: int = 190, fs: int = 15) -> str:
    ok = [x for x in v if x is not None]
    hi, lo = max(ok + [BAL_CUT[1]]) * 1.1, min(ok + [BAL_CUT[0]]) * 1.1
    pl, pr, pt, pb, n = 40, 52, 6, 26, len(v)
    X = lambda i: pl + (w - pl - pr) * i / max(n - 1, 1)  # noqa: E731
    Y = lambda x: pt + (h - pt - pb) * (hi - x) / (hi - lo)  # noqa: E731
    step = (w - pl - pr) / max(n - 1, 1)
    out = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="攻め−守りのバランスの1年推移">' % (w, h)]
    out += [f'<rect x="{X(i) - step / 2:.1f}" y="{pt}" width="{step + .3:.1f}" height="{h - pt - pb}" fill="#b3362c" opacity=".1"/>'
            for i, d in enumerate(days) if gate.get(d) is False]
    for i, x in enumerate(v):
        if x is not None:
            c = {"攻め優勢": "#2f62c9", "中間": "#a9a698", "守り優勢": "#c98a2b"}[side(x)]
            out.append(f'<rect x="{X(i) - step / 2:.1f}" y="{min(Y(x), Y(0)):.1f}" width="{step + .2:.1f}" height="{max(abs(Y(x) - Y(0)), .8):.1f}" fill="{c}"/>')
    out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#1c1b19" opacity=".5"/>'
               f'<text x="{pl - 5}" y="{Y(0) + 5:.1f}" font-size="{fs}" fill="#6b685e" text-anchor="end">0</text>')
    if v[-1] is not None:
        out.append(f'<text x="{w - pr + 6}" y="{Y(v[-1]) + 5:.1f}" font-size="{fs}" font-weight="700" fill="#1c1b19">{_signed(v[-1])}</text>')
    for i in range(1, n):
        if days[i][:7] != days[i - 1][:7] and int(days[i][5:7]) % 3 == 1:
            lab = f"{days[i][:4]}/1" if days[i][5:7] == "01" else f"{int(days[i][5:7])}月"
            out.append(f'<text x="{X(i):.1f}" y="{h - 5}" font-size="{fs}" fill="#6b685e" text-anchor="middle">{lab}</text>')
    return "".join(out) + "</svg>"


def _signed(v: float) -> str:
    return f"{v:+.1f}".replace("-", "−")


def climate(st: dict, bm) -> str:
    """地合いとの関係: sessions since the stop / the reopening, and the attack - defence balance."""
    age = gate_age(list(st["gate"]), "".join(st["gate"].values()))
    out = ""
    if age:
        on, n, more = age
        k = 0 if on and n <= STAGE[0] else 1 if on else 2 if n <= STAGE[1] else 3
        rows = (("再開から60日以内", "+0.7%", "8/9"), ("再開から61日以降", "±0", "6/13"), ("停止から20日以内", "−0.2%", "2/8"), ("停止から21日以降", "−1.9%", "0/5"))
        say = ("更新銘柄が最も効きやすかった時期。", "更新銘柄に平均での優位はない時期。", "更新銘柄に優位はない時期。監視だけ。", "更新銘柄が最も負けやすかった時期。監視だけ。")[k]
        out += (f'<div class="bm-big"><b>{n}</b><span>日目{"以上" if more else ""}</span><span class="bm-tag{" on" if on else ""}">{"再開中（200日線の上）" if on else "停止中（200日線の下）"}</span></div>'
                f'<div class="rm-rec">{say}</div><table class="rm-t rm-c"><tr><th>時期</th><th>20日後・全体との差</th><th>プラスの年</th></tr>'
                + "".join(f'<tr{" class=now" if i == k else ""}><td>{a}</td><td>{b}</td><td>{c}</td></tr>' for i, (a, b, c) in enumerate(rows)) + "</table>")
    if st.get("bal"):
        v = st["bal"][-1]
        s = side(v)
        gate = {d: g == "1" for d, g in st["gate"].items() if g != "-"}
        cells = "".join(f'<div class="{"now" if k == s else ""}"><span>{k}</span><b>{BAL_FALL[k]}%</b></div>' for k in ("攻め優勢", "中間", "守り優勢"))
        out += (f'<div class="bm-h">更新の中身：攻め−守り<small>{_signed(v)}pt・<b>{s}</b></small></div>{bal_svg(st["bal"], st["days"], gate)}'
                f'<div class="bm-h">その後60日以内にQQQが8%超下げた割合<small>2014〜2026年</small></div><div class="bm-kpi rm-b">{cells}</div>')
    return bm.card("rm-climate", "地合いとの関係", out,
                   "攻め＝テック・一般消費・通信・資本財・素材、守り＝ヘルスケア・公益・生活必需品・不動産（Yahooのセクター）。それぞれの「5日以内に更新した割合」の差を5日平均したもの。"
                   "−0.1pt以下を守り優勢、+3.8pt超を攻め優勢とします（2014〜2026年の3分割）。青＝攻め優勢、灰＝中間、黄土＝守り優勢、赤い帯＝QQQが200日線の下。"
                   "急落の割合の差は前半・後半とも同じ向きでしたが、QQQの高値からの距離や変動の大きさと重なる部分があり、上乗せの効果は微妙です。上げを当てる力は安定しません。"
                   "攻め優勢でも2026年の1〜2月と5〜6月は急落しました。時期別の差は60日後ではほぼ消えます。今も上場している銘柄だけの検証で、売買ルールは変えません。") if out else ""


def section(st: dict | None, page: str, root: Path) -> str:
    """The cards above the RS rankings ('' without a state)."""
    if not st or not st.get("share"):
        return ""
    import blue_map as bm
    p = percentile(st, root)
    gate = {d: g == "1" for d, g in st["gate"].items() if g != "-"}
    mk = marks(page)
    today, rest = [r for r in st["stocks"] if r["b"] == 0], [r for r in st["stocks"] if r["b"]]
    five = len(st["stocks"])
    kpi = "".join(f"<div><span>{k}</span><b>{v}</b></div>" for k, v in (("今日更新", st["today"]), ("5日以内", five), ("高値まで3%", st["near"]), ("対象", f'{st["n"]:,}')))
    line = bm.line_svg({"share": st["share"], "days": st["days"]}, {"gate": gate}, 680, 200, 15).replace("上昇トレンド銘柄の割合", "RS線を更新した銘柄の割合")
    c1 = bm.card("rm-sum", "RS線を更新した銘柄", f'<div class="bm-kpi">{kpi}</div><ul class="bm-ul">{"".join(f"<li>{_e(x)}</li>" for x in reading(st, p))}</ul>'
                 f'<div class="bm-h">5日以内に更新した割合・1年（%）<small>赤い帯＝QQQが200日線の下</small></div>{line}',
                 "RS線＝株価÷SPY。過去252営業日の高値を付けた日を「更新」と数えます。対象は株価$10以上・50日平均売買代金$20M以上で、上場から1年分のデータがある銘柄。"
                 "2014〜2026年の検証（今も上場している銘柄のみ）では、この割合とQQQの先行きの関係はほぼありませんでした。相場の予測ではなく、資金がどこに残っているかの地図です。")
    c2 = bm.card("rm-flow", "分野ごとの更新の移り変わり", flow(st, bm.tint) ,
                 "%＝その分野のうち、期間内にRS線を1回以上更新した銘柄の割合。下はその銘柄数。左から右へ新しくなります。大分類をタップすると小分類、小分類をタップすると入っている銘柄が開きます。銘柄をタップすると詳細が出ます。5銘柄未満の小分類は「その他の小分類」にまとめています。更新が多い分野が、その後に勝つ傾向は検証では見つかっていません（地合いが悪い時はむしろ弱め）。買う分野を選ぶ表ではなく、守りから攻めへなどの入れ替わりを見る表です。")
    c3 = bm.card("rm-new", f"更新した銘柄（5営業日以内・{five}）", f'<div class="bm-h rm-ch">今日<small>RS63の高い順</small>{_copy(today)}</div>{table(today, mk, "b")}'
                 f'<div class="bm-h rm-ch">1〜4営業日前{_copy(rest)}</div>{table(rest, mk, "b")}',
                 "RS21・63・189＝21・63・189営業日の騰落率が、対象銘柄の中で下から何%か（青＝80以上、灰＝50未満）。株価＝52週の終値高値からの距離。"
                 "検証では、更新した銘柄のうちRSが高い3分の1は、60日後に全体の上位10%へ入る割合が15〜17%、低い3分の1は5〜7%。ただし平均の差は主に2020年以降で、"
                 "中央値は逆に少し低く、地合い停止中は効きませんでした。大きく伸びる銘柄が混ざりやすい一方、外れも多いという意味です。"
                 "期間による差は小さく、21日だけ高いものは一時的な急騰のことがあるので、63日と189日もそろっているかを見ます。")
    if st["on"] is False:
        c4 = bm.card("rm-kept", f'停止中に粘った銘柄（{len(st["kept"])}）', f'<div class="bm-h rm-ch">更新日数の多い順{_copy(st["kept"])}</div>{table(st["kept"], mk, "d60", 15)}{reopen_html(_json(root / LEDGER))}',
                     "QQQが200日線の下の間だけ表示。トレンドテンプレート○・RS189が80以上で、40営業日以内にRS線を更新した銘柄。右端は60日のうち更新した日数。"
                     "過去9回の再開日では、20日後の平均が全体より+1.0%、更新がなかった強い銘柄は−1.4%。回数が少ないので参考程度です。新規は本命のルールで判断します。")
    else:
        c4 = bm.card("rm-kept", "停止中に粘った銘柄", '<div class="bm-sub">QQQが200日線の下にある間だけ、一覧を表示します。</div>' + reopen_html(_json(root / LEDGER)))
    raw = json.dumps(st, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (bm.msec("①", "RS線の更新", "RS Line Highs", "SPYに対する強さが1年の高値を更新したのは誰か") + c1 + climate(st, bm) + c2 + c3 + c4
            + f'<script id="{STATE_ID}" type="application/json">{raw}</script>')


STYLE = """
#rs-lines .rm-f{display:grid;grid-template-columns:minmax(0,1fr) repeat(4,50px);gap:3px;align-items:center;font-size:12px;padding:2px 0;font-variant-numeric:tabular-nums}#rs-lines .rm-f>span{line-height:1.25;overflow-wrap:anywhere}#rs-lines .rm-f>span small{display:block;font-size:10px;font-weight:400;color:var(--ds-muted,#6b685e)}
#rs-lines .rm-f i{font-style:normal;font-weight:700;text-align:center;border-radius:4px;padding:4px 0;font-size:14px;line-height:1.2}#rs-lines .rm-f i u{text-decoration:none;font-size:10px;font-weight:600;margin-left:1px}#rs-lines .rm-f i small{display:block;font-weight:400;font-size:10px}
#rs-lines .rm-sth{padding-left:10px}#rs-lines .rm-sth>summary{font-weight:400}#rs-lines summary>.rm-f>span>small::after{content:" ▸"}#rs-lines details[open]>summary>.rm-f>span>small::after{content:" ▾"}
#rs-lines .rm-m{background:var(--ds-inset,#efede7);border-radius:8px;padding:8px 10px;margin:4px 0 8px}#rs-lines .rm-mh{display:flex;align-items:center;gap:8px;font-size:11px;color:var(--ds-muted,#6b685e)}#rs-lines .rm-mh .cp{margin-left:auto}
#rs-lines .rm-g{margin-top:8px}#rs-lines .rm-g>b{font-size:12px}#rs-lines .rm-g>b small{font-weight:400;margin-left:6px;color:var(--ds-muted,#6b685e)}#rs-lines .rm-g p{display:flex;flex-wrap:wrap;gap:5px;margin:4px 0 0}
#rs-lines .rm-n{background:var(--ds-card,#f8f7f3);border-radius:6px;padding:5px 8px;font-size:12.5px;font-weight:600;cursor:pointer;font-variant-numeric:tabular-nums}#rs-lines .rm-n em{font-style:normal;font-weight:400;font-size:10.5px;margin-left:4px;color:var(--ds-muted,#6b685e)}#rs-lines .rm-h b{font-size:10.5px;color:var(--ds-muted,#6b685e);text-align:center}
#rs-lines .rm-sec{border-top:1px solid var(--ds-line,#dedbd2)}#rs-lines .rm-sec summary{display:block;list-style:none;cursor:pointer;font-weight:700}#rs-lines .rm-sec summary::-webkit-details-marker{display:none}#rs-lines .rm-sec>.rm-f{padding-left:10px}
#rs-lines .rm-rec{font-size:12px;line-height:1.5;margin:8px 0;color:var(--ds-ink-2,#46443d)}#rs-lines .rm-h span{font-size:10.5px;color:var(--ds-muted,#6b685e)}
#rs-lines .rm-ch{display:flex;align-items:center;gap:4px}#rs-lines .rm-ch .cp{margin-left:auto}
#rs-lines .rm-t{width:100%;border-collapse:collapse;table-layout:fixed;font-size:12px;font-variant-numeric:tabular-nums}#rs-lines .rm-t th,#rs-lines .rm-t td{text-align:right;padding:5px 2px;border-bottom:1px solid var(--ds-line,#dedbd2);white-space:nowrap}#rs-lines .rm-t th{font-size:10.5px;font-weight:600;color:var(--ds-muted,#6b685e)}
#rs-lines .rm-t th:first-child,#rs-lines .rm-t td:first-child{text-align:left;width:34%;white-space:normal;font-weight:700}#rs-lines .rm-t td small{display:block;font-size:10px;font-weight:400;line-height:1.25;color:var(--ds-muted,#6b685e)}#rs-lines .rm-t td em{font-style:normal;font-size:10px;margin-left:5px;border-radius:5px;padding:1px 5px;background:#e3eaf6;color:#23508f}
#rs-lines .rm-c th:first-child,#rs-lines .rm-c td:first-child{width:42%}#rs-lines .rm-c tr.now td{background:#e3eaf6;font-weight:700}#rs-lines .rm-b{grid-template-columns:repeat(3,1fr)}#rs-lines .rm-b .now{background:#e3eaf6;box-shadow:inset 0 0 0 1.5px #2f62c9}
#rs-lines .rm-t td.s{font-weight:700;color:#2f62c9}#rs-lines .rm-t td.w{color:#8a8778}#rs-lines .rm-t tr[data-tkone]{cursor:pointer}
"""


# ---------------------------------------------------------------- state
def embedded_state(text: str) -> dict | None:
    m = STATE_RE.search(text)
    try:
        return json.loads(m.group(1).replace("<\\/", "</")) if m else None
    except ValueError:
        return None


def current(text: str, root: Path) -> dict | None:
    st, seed = embedded_state(text), _json(root / SEED)
    return seed if seed and (not st or seed.get("session", "") >= st.get("session", "")) else st


def _strip(text: str) -> str:
    for a, b in MARKS:
        text = re.sub(re.escape(a) + ".*?" + re.escape(b), "", text, flags=re.S)
    return re.sub(rf'<style id="{STYLE_ID}">.*?</style>', "", text, flags=re.S)


def chip_positions(text: str, gap: dict[str, float]) -> str:
    """参考の印 on the Positions cards: the RS line is within 3% of its 52-week high (never a condition)."""
    text = re.sub(r'<span class="sw-c rsl"[^>]*>[^<]*</span>', "", text)
    a = text.find('id="mc57-swing-screener"')
    b = text.find("</section>", a)
    if a < 0 or b < 0 or not gap:
        return text
    parts = re.split(r'(?=<div class="sw-t[^"]*" data-tkone=")', text[a:b])
    for i, x in enumerate(parts):
        m = re.match(r'<div class="sw-t[^"]*" data-tkone="([^"]+)"', x)
        if m and m.group(1) in gap:
            g = gap[m.group(1)]
            lab = "RS線 高値更新" if g > -.05 else f"RS線 高値まで{abs(g):.1f}%"
            parts[i] = re.sub(r'(<span class="sw-c">RS21 [^<]*</span>)',
                              rf'\1<span class="sw-c rsl" style="background:#d9f3f8;color:#0b6478">{lab}</span>', x, count=1)
    return text[:a] + "".join(parts) + text[b:]


def apply(text: str, root: Path, state: dict | None = None) -> str:
    """Put the section at the top of the RS tab, above the rankings (idempotent; unchanged page without a state or the tab)."""
    import blue_map as bm
    st = state or current(text, root)
    out = _strip(text)
    if st:
        out = chip_positions(out, st.get("gap") or {})
    m = re.search(rf'<section[^>]*id="{TAB_ID}"[^>]*>', out)
    end = out.find("</section>", m.end()) if m else -1
    body = section(st, out, root) if end >= 0 else ""
    if not body:
        print("RS line map: no state or RS tab; section not inserted", flush=True)
        return text
    (h0, h1), (b0, b1) = MARKS
    head = h0 + bm.msec("②", "RSの順位", "RS Ranking", "全銘柄の中で、いま一番強いのは誰か") + h1
    out = out[:m.end()] + f'{b0}<div id="{BOX_ID}">{body}</div>{b1}' + head + out[m.end():]
    base = re.sub(r"</?style[^>]*>", "", bm.STYLE).replace("#t-blue", f"#{BOX_ID}")
    base = "\n".join(x for x in base.split("\n") if not re.match(rf"#{BOX_ID} \.bm-(stack|leg|ix|strip|row|heat|kind|th|grp|tk|draft|copy)\b", x))
    return out.replace("</head>", f'<style id="{STYLE_ID}">{base}{STYLE}</style></head>', 1)


def rerender(text: str, root: Path) -> str:
    return apply(text, root)


def run(frame: pd.DataFrame, det: dict, root: Path, session: str, days: list[str], gate: str) -> None:
    """Daily refresh: writes the seed and the reopening ledger; rerender draws them."""
    st, p = compute(frame, det, spy_line(root), session, days, gate, _json(root / SECTORS).get("sectors"))
    if st is None:
        print("RS line map: inputs do not reach the session; keeping the stored cards", flush=True)
        return
    path = root / LEDGER
    led = _json(path)
    if path.is_file() and "events" not in led:
        raise RuntimeError(f"{LEDGER} is unreadable; not overwritten")
    led = follow(led or {"schema": "rsline-reopen.1", "events": {}}, p, days, gate)
    for f, d in ((SEED, st), (LEDGER, led)):
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    spy = spy_line(root)
    (root / CHART).write_text(json.dumps(chart_data(frame, panel(frame, spy), spy, session, days, gate), separators=(",", ":")), encoding="utf-8")
    import tv_links
    tv_links.write(root)
    print(f"RS line map: {st['today']} today, {len(st['stocks'])}/{st['n']} within {RECENT} sessions", flush=True)
