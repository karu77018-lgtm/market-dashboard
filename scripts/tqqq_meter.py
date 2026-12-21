"""Car-style meter and two-year trend of the TQQQ rule's jittered average (display only).

The needle is the average of the 60 jittered copies (``ens_avg`` in track-record/tqqq-rule.json), the shift
indicator is the published target (that average rounded to the 25% step).  Nothing here feeds an order.

Trend: sessions from ENSEMBLE_FROM on are the published values in the ledger.  Older sessions come from
seed/tqqq-meter-history.json, today's rule recomputed once with tqqq_rule.ensemble_frame on TradingView daily
closes from 1999 (QQQ / TQQQ / VIX / ICE HY OAS, one-day FRED lag), so they are not what the site showed then.
"""
from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path

SEED = Path("seed/tqqq-meter-history.json")
SCHEMA = "tqqq-meter-history.1"
STYLE_ID, SCRIPT_ID = "tqqq-meter-style", "tqqq-meter-script"
DAYS = 504                                     # two years of sessions
EDGES = (0.125, 0.375, 0.625, 0.875)           # where the 25% step changes
GEARS = (("4", 1.0), ("3", 0.75), ("2", 0.5), ("1", 0.25), ("N", 0.0))
ZONES = ("#dcd8cc", "#d3e6d8", "#b4d6be", "#8cc09c", "#5fa577")
INK, MUT, LINE, GO, RED = "#1b1d1c", "#6b685e", "#cfcbc0", "#17685c", "#b23a2e"
SWEEP = 120.0                                  # degrees either side of straight up


def history(ledger: dict | None, root: Path | None = None) -> list[list]:
    """[[day, average, target, QQQ close], ...] for the last DAYS sessions, oldest first."""
    root = root or Path(__file__).resolve().parents[1]
    rows: dict[str, list] = {}
    try:
        seed = json.loads((root / SEED).read_text(encoding="utf-8"))
        if seed.get("schema") == SCHEMA:
            rows = {r[0]: [r[0], float(r[1]), float(r[2]), float(r[3])] for r in seed["rows"]}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        rows = {}
    for d, r in ((ledger or {}).get("days") or {}).items():
        if r.get("ens_avg") is not None and r.get("qqq"):
            rows[d] = [d, float(r["ens_avg"]), float(r.get("target") or 0), float(r["qqq"])]
    return [rows[d] for d in sorted(rows)][-DAYS:]


def _angle(v: float) -> float:
    return -SWEEP + 2 * SWEEP * min(1.0, max(0.0, v))


def _pt(v: float, r: float, cx: float = 110, cy: float = 104) -> tuple[float, float]:
    a = math.radians(_angle(v))
    return cx + r * math.sin(a), cy - r * math.cos(a)


def _arc(a: float, b: float, r: float) -> str:
    (x0, y0), (x1, y1) = _pt(a, r), _pt(b, r)
    return f'M{x0:.1f} {y0:.1f}A{r} {r} 0 {int(_angle(b) - _angle(a) > 180)} 1 {x1:.1f} {y1:.1f}'


def next_step(avg: float, target: float) -> str:
    """How far the average is from moving the target up (and down)."""
    out = []
    if target < 0.999:
        gap = max(0.0, target + 0.125 - avg) * 100
        out.append(f'{(target + 0.25) * 100:.0f}%まで<b>+{gap:.1f}pt</b>')
    if target > 0.001:
        gap = max(0.0, avg - (target - 0.125)) * 100
        out.append(f'{(target - 0.25) * 100:.0f}%まで<b>−{gap:.1f}pt</b>')
    return "<br/>".join(out)


def gauge_svg(avg: float, prev: float | None, copies: int) -> str:
    cuts = (0.0, *EDGES, 1.0)
    zones = "".join(f'<path d="{_arc(cuts[i] + (0.004 if i else 0), cuts[i + 1] - (0.004 if i < 4 else 0), 88)}" '
                    f'stroke="{c}" stroke-width="13"/>' for i, c in enumerate(ZONES))
    ticks = ""
    for k in range(0, 101, 5):
        major = k % 25 == 0
        (x0, y0), (x1, y1) = _pt(k / 100, 78), _pt(k / 100, 69 if major else 74)
        ticks += (f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{INK if major else MUT}" '
                  f'stroke-width="{2 if major else 1}"/>')
        if major:
            x, y = _pt(k / 100, 58)
            ticks += f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" class="tqm-n">{k}</text>'
    run = f'<path d="{_arc(0, avg, 88)}" stroke="{GO}" stroke-width="13"/>' if avg > 0.004 else ""
    (x0, y0), (x1, y1) = _pt(EDGES[0], 80), _pt(EDGES[0], 98)
    start = f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{RED}" stroke-width="2.5"/>'
    ghost = ""
    if prev is not None and abs(prev - avg) >= 0.01:
        ghost = (f'<path d="M108.8 104L110 40L111.2 104Z" fill="{MUT}" opacity=".38" '
                 f'transform="rotate({_angle(prev):.1f} 110 104)"/>')
    label = f'TQQQの買い傾き。ずらし{copies}通りの平均{avg * 100:.1f}%'
    return (f'<svg class="tqm-g" viewBox="0 0 220 172" role="img" aria-label="{label}"><g fill="none">{zones}{run}</g>'
            f'{start}{ticks}{ghost}'
            f'<g class="tqm-needle" style="--to:{_angle(avg):.1f}deg"><path d="M106.6 112L109 30L111 30L113.4 112Z" fill="{RED}"/></g>'
            f'<circle cx="110" cy="104" r="10" fill="{INK}"/><circle cx="110" cy="104" r="3.5" fill="#f7f6f2"/>'
            f'<text x="110" y="146" text-anchor="middle" class="tqm-v">{avg * 100:.1f}<tspan class="tqm-u">%</tspan></text>'
            f'<text x="110" y="163" text-anchor="middle" class="tqm-l">ずらし{copies}通りの平均</text></svg>')


def gears_html(target: float) -> str:
    return '<div class="tqm-gear" aria-hidden="true">' + "".join(
        f'<span{" class=on" if abs(target - v) < 0.01 else ""}><b>{g}</b>{v * 100:.0f}%</span>' for g, v in GEARS) + '</div>'


def trend_html(rows: list[list]) -> str:
    """QQQ (shaded by the target) over the average, sharing one time axis."""
    if len(rows) < 30:
        return ""
    w, l, r, qt, qb, at, ab = 340, 4, 30, 16, 74, 92, 158
    n, q = len(rows), [x[3] for x in rows]
    lo, hi = min(q), max(q)
    step = (w - l - r) / (n - 1)
    X = lambda i: l + i * step
    Q = lambda v: qb - (v - lo) / ((hi - lo) or 1) * (qb - qt)
    A = lambda v: ab - v * (ab - at)
    out = [f'<svg class="tqm-c" viewBox="0 0 {w} 178" role="img" aria-label="過去2年の推移。上がQQQ、下がずらし平均。'
           f'平均は最新{rows[-1][1] * 100:.1f}%、最低{min(x[1] for x in rows) * 100:.0f}%、最高{max(x[1] for x in rows) * 100:.0f}%">']
    i = 0
    while i < n:                                 # background: the target held in each stretch
        j = i
        while j + 1 < n and rows[j + 1][2] == rows[i][2]:
            j += 1
        k = int(round(rows[i][2] * 4))
        if k:
            out.append(f'<rect x="{X(i) - step / 2:.1f}" y="{qt - 4}" width="{(j - i + 1) * step:.1f}" height="{qb - qt + 8}" '
                       f'fill="{ZONES[k]}"/>')
        i = j + 1
    months = [i for i in range(1, n) if rows[i][0][:7] != rows[i - 1][0][:7] and rows[i][0][5:7] in ("01", "04", "07", "10")]
    for i in months:
        out.append(f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="{qt - 4}" y2="{ab}" stroke="{LINE}" stroke-dasharray="2 3"/>')
        if X(i) < w - r - 14:
            out.append(f'<text x="{X(i):.1f}" y="172" class="tqm-t">{rows[i][0][2:4]}/{int(rows[i][0][5:7])}</text>')
    for v in (0, 0.5, 1.0):
        out.append(f'<line x1="{l}" x2="{w - r}" y1="{A(v):.1f}" y2="{A(v):.1f}" stroke="{LINE}"/>'
                   f'<text x="{w - r + 4}" y="{A(v) + 3.5:.1f}" class="tqm-t">{v * 100:.0f}</text>')
    line = "L".join(f'{X(i):.1f} {A(x[1]):.1f}' for i, x in enumerate(rows))
    out.append(f'<path d="M{X(0):.1f} {ab}L{line}L{X(n - 1):.1f} {ab}Z" fill="{GO}" opacity=".18"/>'
               f'<path d="M{line}" fill="none" stroke="{GO}" stroke-width="1.6" stroke-linejoin="round"/>'
               f'<line x1="{l}" x2="{w - r}" y1="{A(EDGES[0]):.1f}" y2="{A(EDGES[0]):.1f}" stroke="{RED}" stroke-width="1.2" stroke-dasharray="5 3"/>'
               '<path d="M' + "L".join(f'{X(i):.1f} {Q(v):.1f}' for i, v in enumerate(q))
               + f'" fill="none" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>'
               f'<circle cx="{X(n - 1):.1f}" cy="{Q(q[-1]):.1f}" r="3" fill="{INK}"/>'
               f'<circle cx="{X(n - 1):.1f}" cy="{A(rows[-1][1]):.1f}" r="3.5" fill="{GO}" stroke="#f7f6f2" stroke-width="1.5"/>'
               f'<text x="{l}" y="9" class="tqm-t tqm-b">QQQ</text><text x="{l}" y="88" class="tqm-t tqm-b">ずらし平均（%）</text>'
               f'<line class="tqm-x" x1="0" x2="0" y1="{qt - 4}" y2="{ab}" stroke="{INK}" stroke-width="1" visibility="hidden"/></svg>')
    data = ";".join(f'{x[0][2:4]}{x[0][5:7]}{x[0][8:]},{x[1] * 100:.1f},{x[2] * 100:.0f},{x[3]:.0f}' for x in rows)
    first_live = next((x[0] for x in rows if x[0] >= "2026-12-15"), None)
    note = '' if rows[0][0] >= "2026-12-15" or not first_live else '12/14以前は、今のルールで計算し直した値（当時サイトに出ていた比率ではない）。'
    return ('<details class="tqm tqm-trend" data-keep="tqm-trend" open><summary>TQQQ買い傾きの推移（2年）</summary>'
            f'<div class="tqm-read" aria-live="polite">なぞると、その日の値が出ます</div><div class="tqm-w" data-rows="{data}" data-l="{l}" data-r="{r}" data-w="{w}">'
            + "".join(out) + '</div><div class="tqm-k"><span>目標</span>'
            + "".join(f'<span><i style="background:{c}"></i>{k * 25}%</span>' for k, c in enumerate(ZONES) if k)
            + f'<span><i class="tqm-d"></i>買い始め 12.5%</span></div><div class="tqm-note">{note}</div></details>')


def meter_html(rec: dict | None, rows: list[list] | None = None, day: str | None = None) -> str:
    """The cluster for the top card, or "" for records made before the average existed."""
    if not rec or rec.get("ens_avg") is None:
        return ""
    avg, tgt = float(rec["ens_avg"]), float(rec.get("target") or 0)
    copies = int(rec.get("ensemble") or 60)
    rows = [x for x in rows or [] if not day or x[0] <= day]
    before = [x for x in rows if day and x[0] < day]
    prev = before[-1][1] if before else None
    side = f'<div class="tqm-tl">TQQQ枠の目標</div><div class="tqm-tv">{tgt * 100:.0f}<small>%</small></div>'
    side += f'<div class="tqm-nx">{next_step(avg, tgt)}</div>'
    if prev is not None:
        side += f'<div class="tqm-pv">前日 {prev * 100:.1f}%</div>'
    return (f'<div class="tqm" data-avg="{html.escape(f"{avg:.4f}")}"><div class="tqm-top">{gauge_svg(avg, prev, copies)}'
            f'<div class="tqm-side">{side}</div>{gears_html(tgt)}</div>'
            '<details class="tqm-more tqm-how"><summary>メーターの読み方</summary><div class="tqm-note">'
            f'条件を少しずつずらした{copies}通りのルールが「TQQQを何%持つか」を出した平均が針。25%刻みに丸めたものが目標（ギア）で、'
            '赤い線の12.5%を超えると25%を買い始める。薄い針は前日。<br/>'
            '0%から上がり始めた23回（2000年以降・計算し直し）のうち、10営業日以内に12.5%へ届いたのは17回（74%）。'
            '残りは失速したので、赤い線を超えるまでは買わない。</div></details></div>')


STYLE = (f'<style id="{STYLE_ID}">'
         '.tqm{margin:8px 0 10px;padding:10px 10px 8px;background:#f7f6f2;border:1px solid #dedbd2;border-radius:12px}'
         '.tqm-top{display:flex;align-items:center;justify-content:center;gap:10px}.tqm-g{flex:1 1 196px;min-width:0;max-width:250px;height:auto;display:block}'
         '.tqm text{font-family:-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;fill:#1b1d1c}'
         '.tqm .tqm-n{font-size:11px;font-weight:700}.tqm .tqm-v{font:800 26px ui-monospace,"SF Mono",Menlo,monospace;letter-spacing:-1px}'
         '.tqm .tqm-u{font-size:14px}.tqm .tqm-l{font-size:10.5px;fill:#6b685e;font-weight:700}'
         '.tqm-needle{transform-origin:110px 104px;transform:rotate(var(--to));animation:tqm-ign 1.5s cubic-bezier(.3,.9,.35,1)}'
         f'@keyframes tqm-ign{{0%{{transform:rotate(-{SWEEP:.0f}deg)}}45%{{transform:rotate({SWEEP:.0f}deg)}}100%{{transform:rotate(var(--to))}}}}'
         '@media (prefers-reduced-motion:reduce){.tqm-needle{animation:none}}'
         '.tqm-side{flex:0 0 auto;min-width:76px}.tqm-tl{font-size:11px;font-weight:700;color:#6b685e}'
         '.tqm-tv{font:800 34px/1.05 ui-monospace,"SF Mono",Menlo,monospace;letter-spacing:-1.5px;color:#1b1d1c}.tqm-tv small{font-size:17px}'
         '.tqm-nx{font-size:11.5px;line-height:1.5;color:#46443d;margin-top:4px;white-space:nowrap}.tqm-nx b{color:#17685c;margin-left:3px}'
         '.tqm-pv{font-size:11px;color:#6b685e;margin-top:2px}'
         '.tqm-gear{flex:0 0 auto;display:flex;flex-direction:column;gap:2px;padding:4px;border-radius:9px;background:#e6e3db}'
         '.tqm-gear span{display:flex;align-items:baseline;justify-content:space-between;gap:5px;padding:1px 6px;border-radius:6px;font-size:10.5px;color:#6b685e;font-variant-numeric:tabular-nums}'
         '.tqm-gear b{font-size:13px}.tqm-gear .on{background:#1b1d1c;color:#f7f6f2}'
         '.tqm-more{margin-top:8px;border-top:1px solid #dedbd2;padding-top:6px}.tqm-more summary{font-size:12px;font-weight:700;color:#46443d;cursor:pointer}'
         '.tqm-trend summary{font-size:12px;font-weight:700;color:#46443d;cursor:pointer}'
         '.tqm-w{max-width:460px;margin:2px auto 0;touch-action:pan-y}.tqm-c{display:block;width:100%;height:auto}'
         '.tqm .tqm-t{font-size:10px;fill:#6b685e}.tqm .tqm-b{font-weight:700;fill:#46443d}'
         '.tqm-read{font-size:11.5px;color:#46443d;margin:4px 0 2px;font-variant-numeric:tabular-nums}'
         '.tqm-k{display:flex;flex-wrap:wrap;gap:2px 10px;font-size:11px;color:#6b685e;margin-top:2px}.tqm-k i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:3px;vertical-align:-1px}'
         '.tqm-k .tqm-d{height:0;width:14px;border-top:2px dashed #b23a2e;border-radius:0;vertical-align:3px}'
         '.tqm-note{font-size:11.5px;line-height:1.6;color:#6b685e;margin-top:3px}'
         '@media (max-width:360px){.tqm-top{gap:6px}.tqm-gear span{padding:1px 4px}}</style>')

SCRIPT = (f'<script id="{SCRIPT_ID}">(function(){{'
          'function show(ev){var w=ev.target.closest&&ev.target.closest(".tqm-w");if(!w)return;'
          'var d=w._d||(w._d=w.dataset.rows.split(";").map(function(s){return s.split(",");}));'
          'var b=w.getBoundingClientRect(),W=+w.dataset.w,l=+w.dataset.l,r=+w.dataset.r;'
          'var i=Math.round(((ev.clientX-b.left)/b.width*W-l)/(W-l-r)*(d.length-1));i=Math.max(0,Math.min(d.length-1,i));'
          'var x=l+i*(W-l-r)/(d.length-1),c=w.querySelector(".tqm-x"),p=d[i],y=p[0];'
          'c.setAttribute("x1",x);c.setAttribute("x2",x);c.setAttribute("visibility","visible");'
          'w.parentNode.querySelector(".tqm-read").textContent="20"+y.slice(0,2)+"/"+(+y.slice(2,4))+"/"+(+y.slice(4))+"　平均 "+p[1]+"%　目標 "+p[2]+"%　QQQ "+p[3];}'
          'document.addEventListener("pointerdown",show);document.addEventListener("pointermove",show);'
          # the two-year trend stays closed for a reader who closed it
          'document.querySelectorAll("details[data-keep]").forEach(function(d){var k="mc57-"+d.dataset.keep;'
          'try{if(localStorage.getItem(k)==="0")d.open=false;}catch(e){}'
          'd.addEventListener("toggle",function(){try{localStorage.setItem(k,d.open?"1":"0");}catch(e){}});});'
          '})();</script>')


def assets(text: str) -> str:
    """Put the stylesheet and the read-out script on the page once."""
    text = re.sub(rf'<style id="{STYLE_ID}">.*?</style>', "", text, flags=re.S)
    text = re.sub(rf'<script id="{SCRIPT_ID}">.*?</script>', "", text, flags=re.S)
    text = text.replace("</head>", STYLE + "</head>", 1)
    i = text.rfind("</body>")
    return text[:i] + SCRIPT + text[i:] if i >= 0 else text
