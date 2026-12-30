"""The one card above the tabs: what to do today, then the TQQQ meter, then everything else folded (display only).

2026-12-21: the 底アラート and 底値チェック cards were merged into the TQQQ card.  Their readings are unchanged
(bottom_alert.reading / bottom_check.reading); here they share one table under a single 底のサイン line.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

STYLE_ID = "top-panel-style"
OLD_CARDS = ("bottom-alert-card", "bottom-check-card")      # separate cards until 2026-12-21
OLD_STYLES = ("bottom-alert-style", "bottom-check-style")


def entry_state(root: Path, day: str | None) -> dict | None:
    """New-entry gate, picks and sleeve share recorded for ``day`` (and the sleeve share of the session before)."""
    try:
        import track_record
        ses = track_record.load(root / track_record.LEDGER)["sessions"]
        cur = ses.get(day or "")
        if not cur:
            return None
        before = [d for d in sorted(ses) if d < day]
        return {"on": cur.get("regime") == "on" and not cur.get("guard"), "picks": len(cur.get("best") or []),
                "prev_pct": ses[before[-1]].get("qqq_pct") if before else None}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _p(x: float) -> str:
    v = round(x * 100, 1)
    return f"{v:.0f}%" if abs(v - round(v)) < 1e-9 else f"{v:.1f}%"


def action(rec: dict, prev: dict | None, pct: int, entry: dict | None = None) -> tuple[str, str, str]:
    """(kind, TQQQ line, single-stock line) for the next open.  TQQQ is a share of the money not in stocks."""
    now = pct / 100 * float(rec.get("target") or 0)
    pct0 = (entry or {}).get("prev_pct")
    was = None if prev is None else (pct if pct0 is None else pct0) / 100 * float(prev.get("target") or 0)
    if was is None:
        kind, tq = "hold", f"TQQQは{_p(now)}" if now else "TQQQは買わない"
    elif now > was + 1e-9:
        kind, tq = "buy", f"TQQQを{_p(now)}へ増やす" if was else f"TQQQを{_p(now)}買う"
    elif now < was - 1e-9:
        kind, tq = "sell", f"TQQQを{_p(now)}へ減らす" if now else "TQQQを全部売る"
    else:
        kind, tq = "hold", f"TQQQは{_p(now)}のまま" if now else "TQQQは買わない"
    if entry is None:
        st = ""
    elif not entry["on"]:
        st = "個別株は新規停止"
    elif entry["picks"]:
        st = f'個別株は本命{entry["picks"]}件を買う'
        kind = "buy" if kind == "hold" else kind
    else:
        st = "個別株は本命なし"
    return kind, tq, st


def note(rec: dict, kind: str, pct: int, entry: dict | None, tq_same: bool = False) -> str:
    """The small line under the action: what would make us move, or what the percentage is a share of."""
    if kind == "hold" and not float(rec.get("target") or 0):
        waits = (["針12.5%超え"] if rec.get("ens_avg") is not None and pct else []) + (
            ["QQQ 200日線超え"] if entry and not entry["on"] else [])
        return "次の目安：" + "・".join(waits) if waits else ""
    if not (pct and float(rec.get("target") or 0)):
        return ""
    base = "TQQQは個別株以外のお金に対する割合"
    if tq_same:   # the share did not change: only a drift of DRIFT_BAND of total assets is traded
        from swing_allocation import DRIFT_BAND
        base += f"。目標とのずれが総資産の{DRIFT_BAND * 100:.0f}%未満なら動かさない"
    return base


def action_html(kind: str, tq: str, st: str, note: str = "") -> str:
    e = html.escape
    word = {"buy": "買う", "sell": "売る", "hold": "待つ"}[kind]
    return (f'<div class="tp-act tp-{kind}" data-action="{kind}"><span class="tp-w">{word}</span><div><b>{e(tq)}</b>'
            + (f'<b>{e(st)}</b>' if st else "") + (f'<small>{e(note)}</small>' if note else "") + '</div></div>')


def fold(title: str, state: str, body: str, tone: str = "", key: str = "") -> str:
    """One line with its current state; the body opens on tap (opening one closes the others)."""
    lamp = f'<u class="tqr-lamp tqr-l-{tone}"></u>' if tone else ""
    return (f'<details class="tp-f" name="tp-fold" data-panel="{key}"><summary><span>{title}</span>'
            f'<span class="tp-s">{lamp}{state}</span></summary><div class="tp-b">{body}</div></details>')


def bottom_fold(alert: dict | None, check: dict | None) -> str:
    """底アラート and 底値チェック as one line, one table and one 判定のしかた."""
    parts = [x for x in (alert, check) if x]
    if not parts:
        return ""
    import bottom_alert
    import bottom_check
    e = html.escape
    fired = [x for x in parts if x["fired"]]
    tone = "amber" if fired else "off"      # never green: this line is not a buy signal
    state = "・".join(e(x["word"]) for x in fired) if fired else ("監視中" if any(x["cls"] for x in parts) else "なし")
    rows = "".join(f'<tr{" class=lit" if lit else ""}><td><u class="tqr-lamp tqr-l-{"amber" if lit else "off"}"></u>{e(k)}</td>'
                   f'<td>{e(v)}</td><td>{e(line)}</td></tr>' for x in parts for k, v, line, lit in x["rows"])
    names = (("底アラート", alert), ("底値チェック", check))
    said = "".join(f'<p><b>{n}：{e(x["word"])}</b>' + (f'<br/>{x["msg"]}' if x["msg"] else "") + '</p>' for n, x in names if x)
    day = max(x["day"] for x in parts)
    old = "・".join([f'{n}は{x["day"][5:].replace("-", "/")}の値' for n, x in names if x and x["day"] < day]
                   + ([check["stale"]] if check and check.get("stale") else []))
    body = ('<div class="tp-rule">ここは参考の表示。<b>売買は上のTQQQの目標だけで決める。</b></div>'
            f'<table class="tp-t"><tr><th>見るもの</th><th>今</th><th>点く条件</th></tr>{rows}</table>{said}'
            + (f'<p>{e(old)}</p>' if old else "")
            + '<details class="tp-how"><summary>判定のしかた</summary><p>' + (f'{e(check["parts"])}<br/>' if check else "")
            + (bottom_check.HOW + "<br/>" if check else "") + (bottom_alert.HOW if alert else "") + '</p></details>')
    return fold("底のサイン（参考）", state, body, tone, "bottom")


STYLE = (f'<style id="{STYLE_ID}">'
         '.tp-act{display:flex;align-items:center;gap:12px;margin:8px 0 6px;padding:9px 12px;border-radius:10px;background:#e6e3db;color:#1b1d1c}'
         '.tp-act .tp-w{flex:0 0 auto;font-size:22px;font-weight:800;letter-spacing:.04em}'
         '.tp-act b{display:block;font-size:14px;line-height:1.5}.tp-act small{display:block;font-size:11.5px;color:#6b685e}'
         '.tp-buy{background:#c6e0cc}.tp-buy .tp-w{color:#17683f}.tp-sell{background:#f1ded9}.tp-sell .tp-w{color:#a3322a}'
         '.tp-f{border-top:1px solid #dedbd2}.tp-f>summary{display:flex;align-items:center;gap:8px;min-height:42px;cursor:pointer;'
         'list-style:none;font-size:13px;font-weight:700;color:#1b1d1c}.tp-f>summary::-webkit-details-marker{display:none}'
         '.tp-f>summary::after{content:"";flex:0 0 auto;width:7px;height:7px;margin:0 3px 5px 0;border-right:2px solid #8a877c;'
         'border-bottom:2px solid #8a877c;transform:rotate(45deg)}.tp-f[open]>summary::after{transform:rotate(225deg);margin:4px 3px 0 0}'
         '.tp-s{margin-left:auto;font-size:12.5px;font-weight:700;color:#46443d;text-align:right}.tp-b{padding:0 0 12px}'
         '.tp-b p{margin:8px 0 0;font-size:12px;line-height:1.65;color:#46443d}.tp-rule{font-size:12px;line-height:1.6;color:#46443d}'
         '.tp-t{width:100%;table-layout:fixed;border-collapse:collapse;margin-top:6px;font-size:12px}.tp-t th{font-size:11px;font-weight:700;color:#6b685e;text-align:left;padding:3px 4px}'
         '.tp-t td{border-top:1px solid #dedbd2;padding:6px 4px;color:#46443d;vertical-align:baseline}.tp-t td:nth-child(2){font-weight:700;color:#1b1d1c;font-variant-numeric:tabular-nums}'
         '.tqr-card .tp-t th,.tqr-card .tp-t td{text-align:left;white-space:normal}.tp-t th:first-child{width:43%}.tp-t th:nth-child(2){width:23%}'
         '.tp-t th:first-child,.tp-t td:first-child{padding-left:0}.tp-t td:last-child{color:#6b685e}'
         '.tp-how{margin-top:8px}.tp-how summary{font-size:12px;color:#467ed6;cursor:pointer}</style>')


def clean(text: str) -> str:
    """Drop the separate cards and styles a page published before 2026-12-21 still carries."""
    for cid in OLD_CARDS:
        m = re.search(rf'<div[^>]*\bid="{cid}"', text)
        if not m:
            continue
        depth = 0
        for tag in re.finditer(r"<(/?)div\b[^>]*>", text[m.start():]):
            depth += -1 if tag.group(1) else 1
            if depth == 0:
                text = text[:m.start()] + text[m.start() + tag.end():]
                break
    for sid in (*OLD_STYLES, STYLE_ID):
        text = re.sub(rf'<style id="{sid}">.*?</style>', "", text, flags=re.S)
    return text


def assets(text: str) -> str:
    return clean(text).replace("</head>", STYLE + "</head>", 1)
