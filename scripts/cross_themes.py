"""横断テーマ (Themes tab, display only) and corrections to the recovered theme membership.

The recovered membership gives each stock one fine theme, so a story that cuts across them (post-quantum
cryptography, neoclouds, space) is split up.  seed/cross-themes.json lists such stories; a stock may be in several.
The card shows, per theme, median returns, how many members are in stage 2, whether the members really move
together, and the same three conditions as テーマ判定 (theme_gate.evaluate, unchanged).

seed/theme-overrides.json fixes unmapped or mislabelled stocks.  refresh_mc57 applies it to data/theme_membership.json,
which feeds the sector / sub-theme displays.  Neither file touches MC57, the swing rules or テーマ枠.

Move-together check: mean pairwise correlation of 60-day returns after removing the market (equal-weight liquid names)
and the technology group.  Random groups of ten sit near 0 (95th percentile 0.05 over 180 days, 2026-12-24 study).
State: seed/cross-themes-state.json.  Members are swapped, and
whole themes switched on and off, once a month by theme_review.py (seed/cross-themes-auto.json).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

SHOWN = 12      # rows before 「残りも見る」
CARD_ID, STYLE_ID = "cross-themes", "cross-themes-style"
DEFS, OVERRIDES, STATE = "seed/cross-themes.json", "seed/theme-overrides.json", "seed/cross-themes-state.json"
START, END = "<!-- CROSS_THEMES_START -->", "<!-- CROSS_THEMES_END -->"
TECH = ("1.", "2.", "8.")
WINDOW, MIN_OBS, STRONG, MID = 60, 30, .30, .15


# ---------------------------------------------------------------- membership corrections (refresh)
def apply_overrides(theme: dict, root: Path) -> dict:
    """Replace or add rows for the listed tickers; everything else stays as recovered."""
    try:
        fixes = json.loads((root / OVERRIDES).read_text(encoding="utf-8"))["overrides"]
    except (OSError, ValueError, KeyError) as exc:
        print(f"theme overrides skipped: {exc!r}", flush=True)
        return theme
    rows = {r.get("ticker"): r for r in theme.get("rows") or [] if isinstance(r, dict)}
    for t, (major, fine, why) in fixes.items():
        rows[t] = {**rows.get(t, {"ticker": t, "industry": None, "sector": None}), "major_theme": major, "theme_id": fine,
                   "theme_name": fine, "tag_method": "OVERRIDE_2026_12", "tag_evidence": why}
    return {**theme, "rows": list(rows.values())}


# ---------------------------------------------------------------- compute (daily refresh)
def cohesion(rets: pd.DataFrame, factors: pd.DataFrame, members: list[str]) -> float | None:
    res = {}
    for t in members:
        y = rets[t]
        k = (y.notna() & factors.notna().all(axis=1)).to_numpy()
        if k.sum() < MIN_OBS:
            continue
        a = np.c_[np.ones(k.sum()), factors.to_numpy()[k]]
        e = np.full(len(y), np.nan)
        e[k] = y.to_numpy()[k] - a @ np.linalg.lstsq(a, y.to_numpy()[k], rcond=None)[0]
        res[t] = e
    if len(res) < 3:
        return None
    c = pd.DataFrame(res).corr(min_periods=MIN_OBS).to_numpy()
    v = c[np.triu_indices(len(c), 1)]
    v = v[~np.isnan(v)]
    return round(float(v.mean()), 2) if len(v) else None


def compute(frame: pd.DataFrame, session: str, themes: list[dict], major: dict[str, str]) -> dict | None:
    from stage_map import weekly_stage
    from theme_gate import evaluate
    c = frame.pivot_table(index="date", columns="ticker", values="close", aggfunc="last").sort_index()
    v = frame.pivot_table(index="date", columns="ticker", values="volume", aggfunc="last").sort_index()
    if c.empty or str(c.index[-1].date()) != session or len(c) < 70:
        return None
    dv = (c * v).tail(50).mean()
    liquid = [t for t in c.columns if dv[t] >= 20e6 and c[t].iloc[-1] >= 5]
    rets = c.pct_change(fill_method=None).clip(-.3, .3).tail(WINDOW)
    tech = [t for t in liquid if str(major.get(t, "")).startswith(TECH)]
    factors = pd.DataFrame({"m": rets[liquid].mean(axis=1), "t": rets[tech].mean(axis=1) if tech else 0.0})
    rows = [{"ticker": t, "theme_name": x["name"]} for x in themes for t in x["members"]]
    gate = {g["theme"]: g for g in evaluate(frame, rows)["themes"]}
    chg = {k: (c.iloc[-1] / c.iloc[-1 - n] - 1) * 100 for k, n in (("w", 5), ("m", 21), ("q", 63))}
    # same stage rule and running week as the ステージ tab, for every member (also below that tab's liquidity floor)
    names = sorted({t for x in themes for t in x["members"]} & set(c.columns))
    st, _, shown = weekly_stage(c[names].resample("W-FRI").last())
    stage = {t: int(st[t].iloc[-1]) if shown[t].iloc[-1] else 0 for t in names}
    out = []
    for x in themes:
        have = [t for t in x["members"] if t in c.columns and pd.notna(c[t].iloc[-1])]
        if len(have) < 3:
            continue
        med = {k: (round(float(s[have].median()), 1) if s[have].notna().any() else None) for k, s in chg.items()}
        judged = [t for t in have if stage.get(t)]
        mem = sorted(((t, None if pd.isna(chg["m"][t]) else round(float(chg["m"][t]), 1), stage.get(t) or 0) for t in have),
                     key=lambda r: -(r[1] if r[1] is not None else -999))
        out.append({"name": x["name"], "note": x["note"], **med, "up": sum(stage[t] == 2 for t in judged), "judged": len(judged),
                    "coh": cohesion(rets, factors, have), "gate": (gate.get(x["name"]) or {}).get("status"),
                    "mem": [list(r) for r in mem]})
    return {"session": session, "themes": out}


# ---------------------------------------------------------------- the card
def _p(v: float | None) -> str:
    return "—" if v is None else f"{v:+.1f}%".replace("-", "−")


def card_html(st: dict) -> str:
    e = html.escape
    rows, rv = [], st.get("review") or {}
    for x in sorted(st["themes"], key=lambda r: -(r["m"] if r["m"] is not None else -999)):
        coh = x["coh"]
        lab, cls = (("連動 強い", "a"), ("連動 中くらい", "b"), ("連動 弱い", "k"))[0 if (coh or 0) >= STRONG else 1 if (coh or 0) >= MID else 2]
        since = (rv.get("since") or {}).get(x["name"])
        new = f'<em class="n1">{"新テーマ" if since == rv.get("session") else "自動"}</em>' if since else ""
        gate = f'<em class="g">3条件 {x["gate"]}</em>' if x["gate"] else ""
        num = "".join(f'<span><small>{n}</small><b class="{"up" if (x[k] or 0) >= 0 else "dn"}">{_p(x[k])}</b></span>'
                      for k, n in (("w", "1週"), ("m", "1ヶ月"), ("q", "3ヶ月")))
        added, off = (rv.get("auto") or {}).get(x["name"]) or {}, (rv.get("paused") or {}).get(x["name"]) or {}
        chips = "".join(f'<button type="button" class="s{s}" data-tkone="{e(t)}"><b>{e(t)}{"<i>自動</i>" if t in added else ""}</b>{_p(m)}</button>'
                        for t, m, s in x["mem"])
        rest = f'<p>休止中（連動が切れた銘柄。戻れば自動で復帰）：{e("・".join(off))}</p>' if off else ""
        srt = " ".join(f'data-{k}="{x[k] if x[k] is not None else -999}"' for k in ("w", "m", "q"))
        rows.append(f'<details class="ct-r" {srt}><summary><span class="n">{e(x["name"])}<small>{len(x["mem"])}銘柄</small></span>'
                    f'<span class="v">{num}<span><small>上昇</small><b>{x["up"]}/{x["judged"]}</b></span></span>'
                    f'<span class="t">{new}<em class="{cls}">{lab}</em>{gate}</span></summary>'
                    f'<p>{e(x["note"])}</p><div class="c">{chips}</div>{rest}</details>')
    done = ""
    if rv.get("session"):
        acts, by = ("新テーマ", "終了", "休眠", "再開", "追加", "外す", "休止", "復帰"), {}
        for th, t, act in rv.get("changes") or []:
            by.setdefault(act, []).append(f"{e(t)}（{e(th)}）" if t else e(th))
        lines = "".join(f"<p><b>{a}</b>　{'、'.join(by[a])}</p>" for a in acts if a in by)
        num = "・".join(f"{a}{len(by[a])}" for a in acts if a in by) or "変更なし"
        done = f'<details class="ct-x ct-rv"><summary>自動見直し {e(rv["session"])}（{num}）</summary>{lines or "<p>変更はありません。</p>"}</details>'
        if rv.get("resting"):
            done += f'<p class="ct-x">休眠中のテーマ（まとまりが切れたもの。戻れば自動で再開）：{e("・".join(rv["resting"]))}</p>'
    if len(rows) > SHOWN:
        done = f'<button type="button" class="ct-all" aria-expanded="false">残り{len(rows) - SHOWN}テーマも見る</button>' + done
    return (f'{START}<div class="card" id="{CARD_ID}" data-noxfold="1"><h2>横断テーマ（{len(rows)}）</h2>'
            '<p class="ct-l">業種の枠をまたぐテーマ。1つの銘柄が複数のテーマに入ります。タップで構成銘柄。</p>'
            '<div class="ct-s" role="group" aria-label="並べ替え"><button type="button" data-k="w">1週</button>'
            '<button type="button" data-k="m" aria-pressed="true">1ヶ月</button><button type="button" data-k="q">3ヶ月</button></div>'
            f'<div id="ct-list">{"".join(rows)}</div>{done}'
            '<details class="ct-x"><summary>説明</summary>騰落率は構成銘柄の中央値。「上昇」は、ステージ2（30週線より上で、線も上向き）の銘柄数と、判定できた銘柄数。'
            '「連動」は、市場全体とテック株の動きを除いたうえで、直近60日に構成銘柄どうしが一緒に動いた度合い（平均相関が0.30以上で強い、0.15以上で中くらい）。'
            '弱いテーマは名前でくくっただけに近く、テーマではなく銘柄ごとに見ます。「3条件」は上のテーマ判定と同じ基準（着火・広がり・過熱でない）で、当てはまるものだけに付きます。'
            'テーマと銘柄は毎月最初の更新で自動で見直します。土台は2026年12月に選んだ22テーマと、投資テーマの辞書です。<b>新テーマ</b>＝辞書にあるテーマのうち、事業内容が合う銘柄が5つ以上、業種の動きだけでは説明できないほど一緒に動き始めたもの。まとまりが切れると終了（最初の22テーマは休眠）。<b>銘柄の追加</b>＝テーマと強く連動し（目安0.50以上・1か月前も同様）、事業内容も合う銘柄（「自動」の印）。<b>休止</b>＝60日・120日とも連動がほぼない状態が1か月前から続く銘柄。辞書にない全く新しい話題は、辞書に足すまで出ません。見直しは「一緒に動くか」を見るもので、成績は検証していません。売買の合図ではなく、売買はPositionsタブのルールで判断します。</details>'
            f'<script>{JS}</script></div>{END}')


JS = """(function(){var c=document.getElementById('cross-themes'),l=document.getElementById('ct-list');
c.querySelectorAll('.ct-s button').forEach(function(b){b.onclick=function(){c.querySelectorAll('.ct-s button').forEach(function(x){x.setAttribute('aria-pressed',x===b)});
Array.prototype.slice.call(l.children).sort(function(p,q){return q.dataset[b.dataset.k]-p.dataset[b.dataset.k]}).forEach(function(x){l.appendChild(x)})}});
var m=c.querySelector('.ct-all');if(m)m.onclick=function(){l.classList.add('all');m.remove()}})();"""

STYLE = f"""<style id="{STYLE_ID}">
#cross-themes .ct-l{{font-size:13px;line-height:1.6;margin:4px 0 8px}}
#cross-themes .ct-s{{display:flex;gap:6px;margin-bottom:6px}}#cross-themes .ct-s button{{font:inherit;font-size:13px;font-weight:600;min-height:38px;padding:0 13px;border:1px solid #cfcbc0;border-radius:9px;background:#f7f6f2;color:#1c1b19;cursor:pointer}}#cross-themes .ct-s button[aria-pressed=true]{{background:#1c1b19!important;color:#fff!important}}
#cross-themes .ct-r{{border-top:1px solid #dedbd2}}#cross-themes .ct-r>summary{{list-style:none;cursor:pointer;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 10px;padding:9px 2px}}#cross-themes .ct-r>summary::-webkit-details-marker{{display:none}}
#cross-themes .n{{font-size:14px;font-weight:700;line-height:1.4}}#cross-themes .n small{{font-size:12px;font-weight:400;color:#6b685e;margin-left:6px}}
#cross-themes .v{{grid-column:1/3;grid-row:2;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;font-variant-numeric:tabular-nums}}#cross-themes .v small{{display:block;font-size:11px;color:#6b685e}}#cross-themes .v b{{font-size:14px}}#cross-themes .up{{color:#126b34}}#cross-themes .dn{{color:#a12d24}}
#cross-themes .t{{display:flex;flex-wrap:wrap;gap:4px;justify-content:flex-end;align-items:flex-start}}#cross-themes em{{font-style:normal;font-size:11px;font-weight:700;border-radius:5px;padding:2px 6px;white-space:nowrap}}#cross-themes em.a{{background:#e2eee4;color:#126b34}}#cross-themes em.b{{background:#e9e6de;color:#46443d}}#cross-themes em.k{{background:#f6ecd6;color:#855606}}#cross-themes em.g{{background:#e6ebf2;color:#3a5987}}
#cross-themes .ct-r p{{font-size:12.5px;line-height:1.6;margin:0 0 8px;color:#46443d}}#cross-themes .c{{display:flex;flex-wrap:wrap;gap:6px;padding-bottom:12px}}
#cross-themes .c button{{font:inherit;font-size:11.5px;line-height:1.25;min-height:38px;padding:3px 8px;border-radius:7px;background:#f7f6f2;color:#46443d;border:1.5px solid #cfcbc0;cursor:pointer;font-variant-numeric:tabular-nums}}#cross-themes .c b i{{font-style:normal;font-size:10px;font-weight:700;color:#3a5987;margin-left:4px}}#cross-themes .ct-rv p{{margin:4px 0}}#cross-themes #ct-list:not(.all)>.ct-r:nth-child(n+{SHOWN + 1}){{display:none}}#cross-themes .ct-all{{font:inherit;font-size:13px;font-weight:600;width:100%;min-height:40px;margin-top:6px;border:1px solid #cfcbc0;border-radius:9px;background:#f7f6f2;color:#1c1b19;cursor:pointer}}#cross-themes em.n1{{background:#1c1b19;color:#fff}}#cross-themes .c b{{display:block;font-size:12.5px;color:#1c1b19}}#cross-themes .c .s1{{border-color:#3d6db8}}#cross-themes .c .s2{{border-color:#17803f}}#cross-themes .c .s3{{border-color:#c98a1b}}#cross-themes .c .s4{{border-color:#b3362c}}
#cross-themes .ct-x{{font-size:12px;line-height:1.65;color:#46443d;margin-top:8px;border-top:1px solid #dedbd2;padding-top:8px}}#cross-themes .ct-x summary{{cursor:pointer;color:#6b685e;font-weight:700}}
@media(min-width:900px){{#cross-themes .ct-r>summary{{grid-template-columns:minmax(0,1fr) 400px 190px;align-items:center}}#cross-themes .v{{grid-column:2;grid-row:1}}#cross-themes .t{{grid-column:3}}}}
</style>"""


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def apply(text: str, st: dict | None) -> str:
    from trend_leaders import _div_end, _find_div
    if not st or not st.get("themes"):
        return text
    out = re.sub(re.escape(START) + r".*?" + re.escape(END), "", text, flags=re.S)
    while (i := _find_div(out, CARD_ID)) >= 0:      # a copy that lost its markers when rotation_split moved it
        end = _div_end(out, i)
        if end < 0:
            return text
        out = out[:i] + out[end:]
    out = re.sub(rf'<style id="{STYLE_ID}">.*?</style>', "", out, flags=re.S)
    i = _find_div(out, "mc57-theme-gate")
    at = _div_end(out, i) if i >= 0 else -1
    if at < 0:
        print("cross themes: テーマ判定 card not found; card not inserted", flush=True)
        return text
    out = out[:at] + card_html(st) + out[at:]
    return out.replace("</head>", STYLE + "</head>", 1)


def rerender(text: str, root: Path) -> str:
    return apply(text, _load(root / STATE))


def build(frame: pd.DataFrame, root: Path, session: str, membership: dict, **review) -> dict | None:
    """Monthly review when due, then today's numbers; writes and returns the state."""
    import theme_review
    defs, rows = _load(root / DEFS), membership.get("rows") or []
    if not defs:
        return None
    major = {r.get("ticker"): r.get("major_theme") or "" for r in rows}
    auto = theme_review.run(frame, session, defs["themes"], major, root, {r.get("ticker"): r.get("industry") for r in rows}, **review)
    st = compute(frame, session, theme_review.effective(defs["themes"], auto), major)
    if st is None:
        return None
    if auto:
        st["review"] = {k: auto.get(k) or {} for k in ("auto", "paused", "resting")} | {
            "session": auto["session"], "changes": auto["log"][-1]["changes"], "since": {x["name"]: x["since"] for x in auto.get("themes") or []}}
    (root / STATE).write_text(json.dumps(st, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"cross themes: {len(st['themes'])}", flush=True)
    return st


def run(text: str, frame: pd.DataFrame, root: Path, session: str, membership: Path) -> str:
    st = build(frame, root, session, _load(membership) or {})
    return rerender(text, root) if st is None else apply(text, st)
