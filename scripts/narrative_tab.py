#!/usr/bin/env python3
"""Narrative tab: fixed story ledger, price-only stages, six time horizons (display only).

Reads seed/narratives.json, downloads adjusted closes (Yahoo), computes each story's
confirmed stage (scripts/narrative_stage.py), the leading/lagging stories and sectors on
1D/1W/1M/1Q/1Y/3Y, the stories behind the tickers on the Positions tab, and keeps a live
log of stage changes with what happened afterwards (track-record/narrative-stages.json).
Optional Jev news tone per story is read from data/jev-narrative.json (shadow only).
Never changes MC57, the swing rules or any other card. Never a trading signal.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from narrative_stage import EXPECT, HORIZONS, STAGES, attach_stock, market_snapshot  # noqa: E402

NAV_START, NAV_END = "<!-- NARRATIVE_NAV_START -->", "<!-- NARRATIVE_NAV_END -->"
SEC_START, SEC_END = "<!-- NARRATIVE_START -->", "<!-- NARRATIVE_END -->"
STY_START, STY_END = "<!-- NARRATIVE_STYLE_START -->", "<!-- NARRATIVE_STYLE_END -->"
TAB_ID = "t-narr"
HLAB = {"1D": "今日", "1W": "1週", "1M": "1か月", "1Q": "四半期", "1Y": "1年", "3Y": "3年"}
ORDER = {"過熱": 0, "浸透": 1, "芽生え": 2, "疑い": 3, "休眠": 4, "崩壊": 5}
STAGE_COLOR = {"過熱": ("#fbe3cf", "#9a4a0c"), "浸透": ("#d7efdf", "#1d6b3c"), "芽生え": ("#e8f4dc", "#4b7a1f"),
               "疑い": ("#f6ecc9", "#7a5b0b"), "休眠": ("#ecebe7", "#5a5850"), "崩壊": ("#f7d9d6", "#9b2c22")}
PAIRS = [("us_ai_semi", "jp_semi"), ("us_ai_power", "jp_power_cable"), ("us_defense", "jp_defense"),
         ("us_banks", "jp_megabank")]
LEDGER = "track-record/narrative-stages.json"
STUDY = "research/narrative-2026-11/results.json"

STYLE = STY_START + """<style id="narrative-style">
#t-narr .nv-tbl{width:100%;border-collapse:collapse;font-size:12px}
#t-narr .nv-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
#t-narr .nv-tbl th{font-weight:600;color:#5a5850;text-align:right;padding:4px 5px;white-space:nowrap;border-bottom:1px solid #e3e1da}
#t-narr .nv-tbl th:first-child,#t-narr .nv-tbl td:first-child{text-align:left;position:sticky;left:0;background:#fff;z-index:1}
#t-narr .nv-tbl td{text-align:right;padding:4px 5px;white-space:nowrap;border-bottom:1px solid #f0efea;font-variant-numeric:tabular-nums}
#t-narr .nv-nm{min-width:104px;max-width:150px;white-space:normal!important;line-height:1.3}
#t-narr .nv-nar{min-width:132px}
#t-narr .nv-j{display:block;font-size:10px;color:#7a4fb3;white-space:nowrap}
#t-narr .nv-st{display:inline-block;padding:1px 6px;border-radius:9px;font-size:11px;font-weight:700}
#t-narr .nv-since{display:block;font-size:10px;color:#8a877c;font-weight:400}
#t-narr .nv-hz{margin:0;padding:0;list-style:none}
#t-narr .nv-hz li{padding:6px 0;border-bottom:1px solid #f0efea;font-size:13px;line-height:1.5}
#t-narr .nv-hz b.h{display:inline-block;min-width:44px;color:#3774d3}
#t-narr .nv-up{color:#1d6b3c}#t-narr .nv-dn{color:#9b2c22}
#t-narr .nv-idx{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 2px}
#t-narr .nv-idx span{background:#f5f4f0;border-radius:6px;padding:3px 7px;font-size:12px}
#t-narr .nv-note{font-size:12px;color:#5a5850;line-height:1.55;margin:6px 0}
#t-narr .nv-copy{width:100%;box-sizing:border-box;font:inherit;font-size:12px;padding:8px;border:1px solid #e3e1da;border-radius:8px;background:#faf9f6;min-height:88px}
#t-narr .nv-btn{margin-top:6px;border:1px solid #c9c6bb;background:#fff;border-radius:8px;padding:5px 12px;font:inherit;font-size:12px}
#nv-log .nv-tbl td:nth-child(2),#nv-log .nv-tbl th:nth-child(2){text-align:left}
#t-narr .nv-ok{color:#1d6b3c;font-weight:700}#t-narr .nv-ng{color:#9b2c22;font-weight:700}
</style>""" + STY_END


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def pct(v, digits=1) -> str:
    if v is None:
        return '<span style="color:#b5b2a8">—</span>'
    cls = "nv-up" if v > 0 else ("nv-dn" if v < 0 else "")
    return f'<span class="{cls}">{v * 100:+.{digits}f}%</span>'


def cell(v) -> str:
    if v is None:
        return '<td style="color:#b5b2a8">—</td>'
    a = min(abs(v) / 0.25, 1.0) * 0.55
    bg = f"rgba(35,130,77,{a:.2f})" if v > 0 else f"rgba(196,61,48,{a:.2f})"
    return f'<td style="background:{bg}">{v * 100:+.1f}%</td>'


def badge(stage: str | None, since: str | None = None) -> str:
    if not stage:
        return "—"
    bg, fg = STAGE_COLOR.get(stage, ("#eee", "#333"))
    s = f'<span class="nv-st" style="background:{bg};color:{fg}">{esc(stage)}</span>'
    return s + (f'<span class="nv-since">{esc(since[5:].replace("-", "/"))}〜</span>' if since else "")


def card(title: str, now: str, body: str, explain: str, cid: str) -> str:
    return (f'<div class="card" id="{cid}" data-source-improvement="narrative"><div class="chd"><h2>{esc(title)}</h2>'
            f'<div class="chd-now">{now}</div></div><details class="cxpl"><summary>読み方</summary>'
            f'<div class="cxpl-b">{explain}</div></details>{body}</div>')


def msec(title: str, en: str, q: str) -> str:
    return (f'<div class="msec"><div class="msec-l">{esc(title)}<span class="msec-en">{esc(en)}</span></div>'
            f'<div class="msec-q">{esc(q)}</div></div>')


# ------------------------------------------------------------------ data
def download(ledger: dict, extra: list[str], start: str = "2021-01-01") -> pd.DataFrame:
    import yfinance as yf
    tickers = set(ledger["benchmarks"].values()) | set(extra)
    for n in ledger["narratives"]:
        tickers |= set(n["members"])
    for m in ("US", "JP"):
        tickers |= set(ledger["sectors"][m]) | set(ledger["indices"][m])
    tickers = sorted(tickers)
    frames = []
    for i in range(0, len(tickers), 40):
        chunk = tickers[i:i + 40]
        d = yf.download(chunk, start=start, progress=False, auto_adjust=True, threads=True)["Close"]
        if isinstance(d, pd.Series):
            d = d.to_frame(chunk[0])
        frames.append(d)
    close = pd.concat(frames, axis=1).sort_index()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    return close.loc[:, ~close.columns.duplicated()]


def positions_tickers(text: str) -> list[tuple[str, str]]:
    a = text.find('<section id="t-alloc"')
    if a < 0:
        return []
    b = text.find("</section>", a)
    sec = text[a:b]
    out, group, seen = [], "", set()
    for m in re.finditer(r'<div class="sw-sec"><span>([^<]{1,30})<small>|<h2>([^<]{1,40})<|data-tkone="([A-Z][A-Z0-9.\-]{0,9})"', sec):
        if m.group(1) or m.group(2):
            group = (m.group(1) or m.group(2)).strip()
        elif m.group(3) and m.group(3) not in seen:
            seen.add(m.group(3))
            out.append((m.group(3), group))
    return out[:30]


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


# ------------------------------------------------------------------ live ledger
def update_ledger(root: Path, snaps: list[dict]) -> dict:
    path = root / LEDGER
    led = load_json(path, {"schema": "narrative-stage-log.v1", "started": None, "current": {}, "log": []})
    for snap in snaps:
        c = snap["_aligned"]
        session = snap["session"]
        for n in snap["narratives"]:
            key = n["id"]
            rel_now = float(n["rel_line"].iloc[-1])
            cur = led["current"].get(key)
            if cur is None:
                led["current"][key] = {"stage": n["stage"], "since": n["since"], "seen": session}
                ch = n.get("recent_changes") or []
                if ch and ch[-1]["date"] == session:  # first run on a day the stage changed: log it too
                    led["log"].append({"session": session, "id": key, "market": snap["market"], "name": n["name"],
                                       "from": ch[-1]["from"], "to": n["stage"], "rel_at": round(rel_now, 6),
                                       "expect": EXPECT.get(n["stage"], 0), "after": {}})
                continue
            if cur.get("seen") == session:
                if cur["stage"] != n["stage"] and led["log"] and led["log"][-1]["id"] == key and led["log"][-1]["session"] == session:
                    led["log"][-1]["to"] = n["stage"]  # same-session rerun with revised data
                    cur["stage"] = n["stage"]
                continue
            if n["stage"] != cur["stage"]:
                led["log"].append({"session": session, "id": key, "market": snap["market"], "name": n["name"],
                                   "from": cur["stage"], "to": n["stage"], "rel_at": round(rel_now, 6),
                                   "expect": EXPECT.get(n["stage"], 0), "after": {}})
                cur.update({"stage": n["stage"], "since": session})
            cur["seen"] = session
        # forward check of logged changes (21 / 63 sessions later, relative to the benchmark)
        for e in led["log"]:
            if e.get("market") != snap["market"]:
                continue
            nar = next((n for n in snap["narratives"] if n["id"] == e["id"]), None)
            if nar is None:
                continue
            line = nar["rel_line"]
            pos = line.index.searchsorted(pd.Timestamp(e["session"]))
            for h in (21, 63):
                if str(h) not in e["after"] and pos + h < len(line):
                    e["after"][str(h)] = round(float(line.iloc[pos + h]) / float(line.iloc[pos]) - 1, 4)
    if led["started"] is None:
        led["started"] = max(s["session"] for s in snaps)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(led, ensure_ascii=False, indent=1), encoding="utf-8")
    return led


# ------------------------------------------------------------------ render
def horizon_card(snap: dict, bench_name: str) -> str:
    idx = "".join(f'<span>{esc(i["name"])} {pct(i["abs"].get("1D"))}／1か月 {pct(i["abs"].get("1M"))}</span>'
                  for i in snap["indices"])
    li = []
    for h, lab in HLAB.items():
        L = snap["leaders"].get(h, {})
        if not L.get("top"):
            continue
        li.append(f'<li><b class="h">{lab}</b>主役：{esc("・".join(L["top"]))}'
                  f'<br><span style="color:#8a877c">不振：{esc("・".join(L["bottom"]))}｜'
                  f'セクター上位：{esc("・".join(L.get("sec_top", [])))}／下位：{esc("・".join(L.get("sec_bottom", [])))}</span></li>')
    explain = (f"物語ごとの構成銘柄を等ウェイトで束ね、{esc(bench_name)}に対する相対の騰落率で並べた主役と不振。"
               "今日・1週・1か月・四半期・1年・3年の6つの時間軸で、同じ物差しを毎日当てる（その日のニュースで書き換えない）。"
               "セクターはETF（米国はSPDR 11業種、日本はTOPIX-17業種ETF）の相対騰落率。売買指示ではない。")
    return card("時間軸ごとの主役と不振", f'<b>{esc(snap["session"][5:].replace("-", "/"))}</b><span>終値基準</span>',
                f'<div class="nv-idx">{idx}</div><ul class="nv-hz">{"".join(li)}</ul>', explain, f"nv-hz-{snap['market'].lower()}")


def jev_cols(jev: dict, nid: str) -> str:
    r = (jev.get("narratives") or {}).get(nid) if jev else None
    if not r or r.get("support") is None:
        return '<td style="color:#b5b2a8">—</td>'
    s, w = r.get("support"), r.get("weaken")
    return f'<td>{s * 100:.0f}／{(w or 0) * 100:.0f}<span class="nv-since">{int(r.get("headlines", 0))}本</span></td>'


def jev_study_note(study: dict) -> str:
    j = study.get("jev") or {}
    t = j.get("by_tone_third") or {}
    c = j.get("correlations") or {}
    if not t or "強気" not in t or "弱気" not in t:
        return ""
    return ("<br>Jevの見出し判定の過去検証（2024年11月〜2026年11月の月次、29本で"
            f"{j.get('rows', 0)}件）：強気の月はその後21営業日で市場を上回った割合が{t['強気']['hit21'] * 100:.0f}%、"
            f"弱気の月は{t['弱気']['hit21'] * 100:.0f}%。順位の相関は{c.get('corr_tone_f21', 0):+.2f}と弱いが、2年とも同じ向きで、"
            "その月の値動きを差し引いても残った。過熱感の質問は効かなかった。期間が2年と短いので参考値。")


def stage_card(snap: dict, bench_name: str, study: dict, jev: dict | None) -> str:
    rows = sorted(snap["narratives"], key=lambda n: (ORDER.get(n["stage"], 9), -(n["rel"].get("1Q") or -9)))
    has_jev = bool(jev and jev.get("narratives"))
    jd = (jev or {}).get("session") or ""
    head = "".join(f"<th>{HLAB[h]}</th>" for h in HORIZONS) + (f"<th>ニュース<br>支持／否定<br>（Jev {esc(jd[5:].replace('-', '/'))}）</th>" if has_jev else "")
    body = ""
    for n in rows:
        body += (f'<tr><td class="nv-nm">{esc(n["name"])}</td><td style="text-align:center">{badge(n["stage"], n["since"])}</td>'
                 + "".join(cell(n["rel"].get(h)) for h in HORIZONS) + (jev_cols(jev, n["id"]) if has_jev else "") + "</tr>")
    counts = {s: sum(1 for n in snap["narratives"] if n["stage"] == s) for s in STAGES}
    now = f'<b>{counts["浸透"] + counts["過熱"]}</b><span>浸透・過熱／{len(rows)}本</span>'
    t = (study.get("tables") or {}).get("US" if snap["market"] == "US" else "JP", {})

    def st(s, k):
        v = (t.get(s) or {}).get(k)
        return "—" if v is None else f"{v * 100:+.1f}%" if k.startswith("med") else f"{v * 100:.0f}%"
    ev = ""
    if t:
        ev = ("2016〜2026年の検証（この市場、63営業日後の相対騰落率の中央値／上回った割合）："
              + "、".join(f"{s} {st(s, 'med63')}／{st(s, 'hit63')}" for s in ("過熱", "浸透", "芽生え", "疑い", "休眠", "崩壊"))
              + f"（全日 {st('全日', 'med63')}／{st('全日', 'hit63')}）。")
    explain = (
        f"数字は{esc(bench_name)}に対する相対の騰落率。ステージは値動きだけで決め、新しい段階が3営業日続いたときだけ切り替える。"
        "<b>芽生え</b>＝1年では負けていたが3か月で相対的に上向き・50日線上。<b>浸透</b>＝上向きの200日線の上で6か月・1年とも相対で勝っている。"
        "<b>過熱</b>＝200日線からの上離れが自分の年間の値動きの幅（ボラティリティ）を超えた。<b>疑い</b>＝1年では勝っているのに50日線を割り、1か月で相対的に負けている。"
        "<b>崩壊</b>＝下向きの200日線の下で6か月相対的に負けている。<b>休眠</b>＝それ以外。"
        f"<br>{ev}<br>分かったこと：<b>崩壊</b>の物語はその後も負けやすく下振れも最大（下位10%で−20%）。<b>過熱</b>はすぐ危険ではなく、勢いが続きやすい（ただし2021年以降の米国では平均並み）。"
        "<b>疑い</b>に入った物語の約半分は浸透に戻り、崩壊まで行くのは1割未満。物語の中だけで比べると差は小さく（浸透＞崩壊は29本中17本）、"
        "ステージは<b>目線を固定するための分類</b>で、売買のタイミングではない。構成銘柄は今日の選定で、のちに消えた銘柄は含まない。"
        + ("<br>ニュース支持／否定＝Jevが各物語の見出しを読み、物語を強める／弱める確率（%）。検証中の参考値（シャドー）で、ステージの判定には使わない。" if has_jev else "")
        + jev_study_note(study))
    return card("物語のステージ（台帳）", now,
                f'<div class="nv-wrap"><table class="nv-tbl"><thead><tr><th>物語</th><th style="text-align:center">ステージ</th>{head}</tr></thead><tbody>{body}</tbody></table></div>',
                explain, f"nv-stage-{snap['market'].lower()}")


def sector_card(snap: dict, bench_name: str) -> str:
    rows = sorted(snap["sectors"], key=lambda s: -(s["rel"].get("1M") or -9))
    head = "".join(f"<th>{HLAB[h]}</th>" for h in HORIZONS)
    body = "".join(f'<tr><td class="nv-nm">{esc(s["name"])}</td>' + "".join(cell(s["rel"].get(h)) for h in HORIZONS) + "</tr>"
                   for s in rows)
    top = rows[0]["name"] if rows else "—"
    explain = (f"業種ETFの{esc(bench_name)}に対する相対騰落率。1か月で強い順。短い時間軸だけ強い業種は資金の一時的な避難先、"
               "四半期・1年でも強い業種は流れの本流、と見分ける。売買指示ではない。")
    return card("セクター・ローテーション（時間軸別）", f'<b style="font-size:15px">{esc(top)}</b><span>1か月の首位</span>',
                f'<div class="nv-wrap"><table class="nv-tbl"><thead><tr><th>業種</th>{head}</tr></thead><tbody>{body}</tbody></table></div>',
                explain, f"nv-sec-{snap['market'].lower()}")


def stock_card(stocks: list[dict], jev_rank: dict) -> str:
    if not stocks:
        body = '<div class="nv-note">今日はPositionsタブに銘柄がありません。</div>'
    else:
        jr = {r.get("ticker"): r for r in (jev_rank.get("rows") or [])}
        head = "".join(f"<th>{HLAB[h]}</th>" for h in HORIZONS)
        body = ""
        for s in stocks:
            j = jr.get(s["ticker"])
            jtxt = (f'<span class="nv-j">Jev 材料:{esc(j.get("top_catalyst_label") or "—")}</span><span class="nv-j">Jev リスク:{esc(j.get("top_risk_label") or "—")}</span>'
                    if j else "")
            nar = (f'{esc(s["narrative"])} {badge(s["narrative_stage"])}<span class="nv-since">{esc(s["link"])}</span>'
                   if s["narrative"] else f'<span style="color:#8a877c">連動する物語なし</span><span class="nv-since">{esc(s["link"] or "")}</span>')
            nar = nar + jtxt
            body += (f'<tr><td class="nv-nm"><b>{esc(s["ticker"])}</b><span class="nv-since">{esc(s["group"].replace("（監視）", ""))}</span></td>'
                     f'<td style="text-align:center">{badge(s["stage"])}</td><td class="nv-nm nv-nar" style="text-align:left">{nar}</td>'
                     + "".join(cell(s["rel"].get(h)) for h in HORIZONS) + "</tr>")
        body = (f'<div class="nv-wrap"><table class="nv-tbl"><thead><tr><th>銘柄</th><th style="text-align:center">銘柄の<br>ステージ</th>'
                f'<th style="text-align:left">乗っている物語</th>{head}</tr></thead><tbody>{body}</tbody></table></div>')
    explain = ("Positionsタブ（本命・まだ入れる・次の候補・監視枠）に今出ている銘柄。銘柄のステージは物語と同じルールをS&amp;P500との相対で当てたもの。"
               "乗っている物語は、台帳の構成銘柄ならそれ、違えば過去6か月の日々の値動きが一番そろう物語（相関0.4以上のときだけ表示）。"
               "数字はS&amp;P500に対する相対騰落率。物語のステージが疑い・崩壊の銘柄に注意すべきかはまだ検証していない（表示のみ）。Jevは既存のニュース評価の上位材料・リスク。売買指示ではない。")
    return card("Positionsの銘柄と物語", f'<b>{len(stocks)}</b><span>銘柄</span>', body, explain, "nv-stocks")


def pair_card(us: dict, jp: dict | None) -> str:
    if not jp:
        return ""
    U = {n["id"]: n for n in us["narratives"]}
    J = {n["id"]: n for n in jp["narratives"]}
    body = ""
    for a, b in PAIRS:
        if a in U and b in J:
            body += (f'<tr><td class="nv-nm">{esc(U[a]["name"])}<span class="nv-since">↔ {esc(J[b]["name"])}</span></td>'
                     f'<td style="text-align:center">{badge(U[a]["stage"])}</td><td style="text-align:center">{badge(J[b]["stage"])}</td>'
                     f'{cell(U[a]["rel"].get("1M"))}{cell(J[b]["rel"].get("1M"))}{cell(U[a]["rel"].get("1Y"))}{cell(J[b]["rel"].get("1Y"))}</tr>')
    explain = "同じ物語の米国側と日本側。数字はそれぞれの市場（S&amp;P500・TOPIX）に対する相対騰落率。日米でステージがずれたときは、どちらが先に動いたかを見る材料。売買指示ではない。"
    return card("日米で同じ物語", "<span>米国／日本</span>",
                f'<div class="nv-wrap"><table class="nv-tbl"><thead><tr><th>物語</th><th>米</th><th>日</th><th>米 1か月</th><th>日 1か月</th><th>米 1年</th><th>日 1年</th></tr></thead><tbody>{body}</tbody></table></div>',
                explain, "nv-pairs")


def note_text(led: dict, snaps: list[dict]) -> str:
    sess = max(s["session"] for s in snaps)
    today = [e for e in led["log"] if e["session"] == sess]
    head = f"【物語のステージ変化 {sess.replace('-', '/')}】"
    if today:
        body = "\n".join(f"・{'米' if e['market'] == 'US' else '日'} {e['name']}：{e['from']}→{e['to']}" for e in today)
    else:
        us = next(s for s in snaps if s["market"] == "US")
        body = "ステージの変化なし（1か月の主役：" + "・".join(us["leaders"]["1M"]["top"]) + "）"
    return head + "\n" + body + "\n※値動きだけで決めた分類で、売買の推奨ではありません。"


def log_card(led: dict, snaps: list[dict]) -> str:
    rows = ""
    for e in led["log"][::-1][:40]:
        def res(h):
            v = e["after"].get(h)
            if v is None:
                return '<td style="color:#b5b2a8">待ち</td>'
            mark = ""
            if e.get("expect"):
                mark = ' <span class="nv-ok">○</span>' if v * e["expect"] > 0 else ' <span class="nv-ng">×</span>'
            return f"<td>{v * 100:+.1f}%{mark}</td>"
        rows += (f'<tr><td>{esc(e["session"][5:].replace("-", "/"))}</td><td class="nv-nm">{"米" if e["market"] == "US" else "日"} {esc(e["name"])}</td>'
                 f'<td style="text-align:center">{badge(e["from"])}→{badge(e["to"])}</td>{res("21")}{res("63")}</tr>')
    judged = [e for e in led["log"] if e.get("expect") and "63" in e["after"]]
    ok = sum(1 for e in judged if e["after"]["63"] * e["expect"] > 0)
    now = f'<b>{len(led["log"])}</b><span>記録（{esc((led.get("started") or "")[5:].replace("-", "/"))}〜）</span>'
    table = (f'<div class="nv-wrap"><table class="nv-tbl"><thead><tr><th>日付</th><th>物語</th><th style="text-align:center">変化</th>'
             f'<th>21日後</th><th>63日後</th></tr></thead><tbody>{rows}</tbody></table></div>' if rows else
             '<div class="nv-note">記録はこれから。ステージが変わった日に自動で追加されます。</div>')
    score = f'<div class="nv-note">答え合わせ（63日後）：{ok}／{len(judged)}件が想定どおり。</div>' if judged else ""
    txt = note_text(led, snaps)
    copy = (f'<div class="nv-note" style="margin-top:10px"><b>note無料部分用</b>（ステージが変わったことだけ）</div>'
            f'<textarea class="nv-copy" readonly id="nv-note-text">{esc(txt)}</textarea>'
            '<button class="nv-btn" onclick="(function(b){var t=document.getElementById(\'nv-note-text\');'
            't.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand(\'copy\')}'
            'b.textContent=\'コピーしました\';})(this)">コピー</button>')
    explain = ("その日に表示したステージの変化を、あとから書き換えずに残す記録（外れも消さない）。21日後・63日後の相対騰落率を自動で書き込む。"
               "○×は検証で裏付けのある向き（浸透・過熱→市場を上回る、崩壊→下回る）だけに付け、芽生え・疑い・休眠は想定なしで印を付けない。"
               "note用の文面は変化した物語だけを載せ、変化がない日は1か月の主役だけを書く。売買指示ではない。")
    return card("ステージ変化の記録", now, table + score + copy, explain, "nv-log")


def render_section(us: dict, jp: dict | None, stocks: list[dict], led: dict, study: dict, jev: dict, jev_rank: dict) -> str:
    intro = ('<div class="sub tab-intro" id="t-narr-intro" style="margin:2px 0 8px">相場の<b>物語（ナラティブ）</b>を固定の台帳で追う。'
             '物語は先に登録し、毎日は値動きで<b>ステージ</b>を当てるだけ（ニュースで書き換えない）。時間軸は今日・1週・1か月・四半期・1年・3年。</div>')
    parts = [SEC_START, f'<section id="{TAB_ID}">', intro,
             msec("① 今日の相場", "Market by Horizon", "時間軸ごとに何が主役か"), horizon_card(us, "S&P500"),
             msec("② 物語", "Narrative Ledger", "どの物語がどの段階か"), stage_card(us, "S&P500", study, jev),
             msec("③ セクター", "Sector Rotation", "資金の移り先を時間軸で"), sector_card(us, "S&P500"),
             msec("④ 個別株", "Positions × Narrative", "Positionsの銘柄はどの物語に乗っているか"), stock_card(stocks, jev_rank),
             msec("⑤ 日米", "US × Japan", "同じ物語の足並み"), pair_card(us, jp),
             msec("⑥ 記録", "Stage Log", "変化の記録とnote用の文面"), log_card(led, [s for s in (us, jp) if s]),
             "</section>", SEC_END]
    return "".join(parts)


def strip_between(text: str, a: str, b: str) -> str:
    while a in text and b in text:
        i, j = text.find(a), text.find(b, text.find(a))
        if j < 0:
            break
        text = text[:i] + text[j + len(b):]
    return text


def insert(text: str, section: str) -> str:
    for a, b in ((NAV_START, NAV_END), (SEC_START, SEC_END), (STY_START, STY_END)):
        text = strip_between(text, a, b)
    nav = (f'{NAV_START}<a class="tabx" href="#{TAB_ID}" onclick="tab(\'{TAB_ID}\',this);return false;">Narrative</a>{NAV_END}')
    anchor = '<a class="tabx" href="#t-movers"'
    if anchor in text:
        text = text.replace(anchor, nav + anchor, 1)
    else:
        text = text.replace("</nav>", nav + "</nav>", 1)
    footer = "<footer class='disc'>" if "<footer class='disc'>" in text else '<footer class="disc">'
    if footer not in text:
        raise RuntimeError("footer anchor not found")
    text = text.replace(footer, section + footer, 1)
    return text.replace("</head>", STYLE + "</head>", 1)


def public_payload(snap: dict) -> dict:
    keep = {k: v for k, v in snap.items() if not k.startswith("_")}
    keep["narratives"] = [{k: v for k, v in n.items() if k not in ("rel_line", "index")} for n in snap["narratives"]]
    return keep


def build(root: Path, text: str, close: pd.DataFrame | None = None) -> tuple[str, dict]:
    ledger = json.loads((root / "seed/narratives.json").read_text(encoding="utf-8"))
    pos = positions_tickers(text)
    if close is None:
        close = download(ledger, [t for t, _ in pos])
    us = market_snapshot(close, ledger, "US")
    try:
        jp = market_snapshot(close, ledger, "JP")
    except Exception as exc:
        print(f"narrative JP skipped: {exc!r}", flush=True)
        jp = None
    stocks = []
    for t, g in pos:
        try:
            s = attach_stock(us["_aligned"] if t in us["_aligned"].columns else close.reindex(us["_aligned"].index).ffill(limit=5), us, t, ledger)
        except Exception:
            s = None
        if s:
            s["group"] = g
            stocks.append(s)
    led = update_ledger(root, [s for s in (us, jp) if s])
    study = load_json(root / STUDY, {})
    study["jev"] = load_json(root / "research/narrative-2026-11/jev-results.json", {})
    jev = load_json(root / "data/jev-narrative.json", {})
    if jev.get("session") and jev["session"] < us["session"]:
        jev["stale"] = True
    jev_rank = load_json(root / "data/jev-ranking.json", {})
    section = render_section(us, jp, stocks, led, study, jev, jev_rank)
    payload = {"generated": date.today().isoformat(), "US": public_payload(us), "JP": public_payload(jp) if jp else None,
               "stocks": stocks, "note_text": note_text(led, [s for s in (us, jp) if s])}
    return insert(text, section), payload


def run(text: str, root: Path, session: str | None = None) -> str:
    new, payload = build(root, text)
    (root / "data").mkdir(exist_ok=True)
    (root / "data/narrative.json").write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"narrative tab: US {payload['US']['session']} {len(payload['US']['narratives'])} stories, {len(payload['stocks'])} stocks", flush=True)
    return new


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", default="source-mc57.html")
    ap.add_argument("--closes", help="optional parquet of adjusted closes (local testing)")
    a = ap.parse_args()
    path = Path(a.html)
    root = path.resolve().parent
    text = path.read_text(encoding="utf-8")
    close = pd.read_parquet(a.closes) if a.closes else None
    new, payload = build(root, text, close)
    path.write_text(new, encoding="utf-8")
    (root / "data").mkdir(exist_ok=True)
    (root / "data/narrative.json").write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"narrative tab: US {payload['US']['session']}, {len(payload['stocks'])} stocks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
