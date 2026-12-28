#!/usr/bin/env python3
"""Add breadth cards and independent candle shards to the recovered dashboard."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


def axis_html(dates: list[pd.Timestamp]) -> str:
    n = len(dates)
    positions = sorted({0, round((n - 1) * .25), round((n - 1) * .5),
                        round((n - 1) * .75), n - 1})
    return '<div class="dax mc57-breadth-axis" aria-label="日付軸">' + ''.join(
        f'<span>{dates[i].strftime("%y/%-m")}</span>' for i in positions
    ) + '</div>'


def nice_ticks(lo: float, hi: float, count: int = 3) -> list[float]:
    """Round gridline values strictly inside (lo, hi), about ``count`` of them."""
    span = hi - lo
    if span <= 0:
        return []
    raw = span / (count + 1)
    mag = 10 ** np.floor(np.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    first = np.ceil(lo / step) * step
    ticks, t = [], first
    while t < hi - step * .12:
        if t > lo + step * .12:
            ticks.append(float(round(t, 10)))
        t += step
    return ticks


def svg_line(values: list[float], color: str, *, zero: bool = False, unit: str = "") -> str:
    """Same chart format as the dashboard's other history cards: gridlines with
    right-aligned value labels, one 2px series and an end dot."""
    width, height, pad = 680, 180, 7
    good = [float(v) for v in values if np.isfinite(v)]
    lo, hi = min(good), max(good)
    if zero:
        lo, hi = min(lo, 0.0), max(hi, 0.0)
    margin = max((hi - lo) * .08, 1.0)
    lo, hi = lo - margin, hi + margin
    span = hi - lo or 1.0
    x = lambda i: pad + i * (width - 2 * pad) / max(1, len(values) - 1)
    y = lambda v: pad + (1 - (v - lo) / span) * (height - 2 * pad)
    pts = ' '.join(f'{x(i):.1f},{y(float(v)):.1f}' for i, v in enumerate(values))
    grid = ''
    for t in nice_ticks(lo, hi, 4 if zero else 3):
        if zero and abs(t) < 1e-9:
            continue
        label = f'{t:.0f}{unit}' if unit else (f'{t:+.0f}' if zero else f'{t:g}')
        grid += (f'<line x1="{pad}" x2="{width-pad}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="#e3e1db" stroke-width="1"/>'
                 f'<text x="{width-pad}" y="{y(t)-2:.1f}" fill="#aaa591" font-size="20" font-weight="600" '
                 f'text-anchor="end">{label.replace("-", "−")}</text>')
    zero_line = ''
    if zero and lo <= 0 <= hi:
        zero_line = (f'<line x1="{pad}" y1="{y(0):.1f}" x2="{width-pad}" y2="{y(0):.1f}" '
                     'stroke="#817e73" stroke-width="1" stroke-dasharray="4 3"/>'
                     f'<text x="{width-pad}" y="{y(0)-2:.1f}" fill="#aaa591" font-size="20" font-weight="600" '
                     'text-anchor="end">0</text>')
    return (f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none">{grid}{zero_line}'
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>'
            f'<circle cx="{x(len(values)-1):.1f}" cy="{y(values[-1]):.1f}" r="3.5" fill="{color}"/>'
            '</svg>')


def breadth_cards(frame: pd.DataFrame) -> str:
    close = frame.pivot_table(index="date", columns="ticker", values="close", aggfunc="last").sort_index()
    sma50 = close.rolling(50, min_periods=50).mean()
    valid50 = sma50.notna().sum(axis=1)
    universe = close.notna().sum(axis=1)
    pct50 = ((close > sma50).sum(axis=1) / valid50.replace(0, np.nan) * 100)
    pct50 = pct50[valid50 >= (universe * .6).clip(lower=30)].dropna().iloc[-504:]

    high52 = close.rolling(252, min_periods=252).max()
    low52 = close.rolling(252, min_periods=252).min()
    nh = ((close >= high52) & high52.notna()).sum(axis=1)
    nl = ((close <= low52) & low52.notna()).sum(axis=1)
    valid252 = high52.notna().sum(axis=1)
    ok = valid252 >= (universe * .6).clip(lower=30)
    net = (nh - nl)[ok].dropna().iloc[-504:]
    dates50, dates_net = list(pct50.index), list(net.index)
    if len(pct50) < 5 or len(net) < 5:
        raise RuntimeError("not enough history for the 50MA and 52-week breadth cards")
    return (
        '<div class="card" data-source-improvement="50ma-participation">'
        '<div class="chd"><h2>ブレッドス推移（50日線上の割合）</h2>'
        f'<div class="chd-now" style="color:#7ff0a8"><b>{pct50.iloc[-1]:.0f}%</b><span>50日線上</span></div></div>'
        '<details class="cxpl"><summary>読み方</summary><div class="cxpl-b">'
        '全銘柄のうち終値が50日移動平均線を上回る割合。短中期の買い参加の広がり。</div></details>'
        f'<div class="chart">{svg_line(pct50.tolist(), "#1f4b8f", unit="%")}{axis_html(dates50)}</div></div>'
        '<div class="card" data-source-improvement="52week-high-low">'
        '<div class="chd"><h2>52週 新高値 − 新安値</h2>'
        f'<div class="chd-now" style="color:{"#37b56c" if net.iloc[-1] >= 0 else "#d95b5b"}">'
        f'<b>{int(net.iloc[-1]):+d}</b><span>新高値 {int(nh.loc[net.index[-1]])} / 新安値 {int(nl.loc[net.index[-1]])}</span></div></div>'
        '<details class="cxpl"><summary>読み方</summary><div class="cxpl-b">'
        '当日の52週新高値銘柄数から新安値銘柄数を引いた値。0より上は内部拡大、下は内部悪化。</div></details>'
        f'<div class="chart">{svg_line(net.astype(float).tolist(), "#1f4b8f", zero=True)}{axis_html(dates_net)}</div></div>'
    )

def write_candle_shards(frame: pd.DataFrame, out_dir: Path, session: str) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    shards: dict[int, dict[str, list[list]]] = {i: {} for i in range(32)}
    index: dict[str, int] = {}
    for ticker, group in frame.sort_values("date").groupby("ticker", sort=True):
        rows = []
        for r in group.tail(260).itertuples(index=False):
            values = [r.date.strftime("%Y-%m-%d"), r.open, r.high, r.low, r.close, r.volume]
            if any(pd.isna(v) for v in values[1:5]):
                continue
            rows.append([values[0], round(float(values[1]), 4), round(float(values[2]), 4),
                         round(float(values[3]), 4), round(float(values[4]), 4),
                         int(values[5]) if pd.notna(values[5]) else None])
        if not rows:
            continue
        shard = int(hashlib.sha256(str(ticker).encode()).hexdigest()[:8], 16) % 32
        shards[shard][str(ticker)] = rows
        index[str(ticker)] = shard
    for number, payload in shards.items():
        (out_dir / f"shard-{number:02d}.json").write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
    meta = {"schema": "source-mc57.candles.1", "session_date": session,
            "max_bars_per_ticker": 260, "ticker_count": len(index), "shard_count": 32,
            "ticker_to_shard": index}
    (out_dir / "index.json").write_text(
        json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    return meta


STYLE = r'''
<style id="mc57-candle-style">
.mc57-candle{margin:2px 0 12px;border:1px solid #d8d6cd;border-radius:9px;background:#f8f7f3;padding:8px;min-height:300px;box-sizing:border-box}
.mc57-candle-h{display:flex;justify-content:space-between;align-items:center;font-size:10px;color:#565243;margin-bottom:5px}
.mc57-candle-btns{display:flex;gap:4px}.mc57-candle-btns button{border:1px solid #c9c6bc;background:#efeee9;color:#35332e;border-radius:5px;font-size:10px;padding:3px 8px}.mc57-candle-btns button.on{background:#2457a6;color:white}
.mc57-candle svg{width:100%;height:auto;display:block}.mc57-candle-msg{height:280px;display:flex;align-items:center;justify-content:center;color:#747167;font-size:11px}
.mc57-candle-lg{display:flex;flex-wrap:wrap;gap:4px 10px;font-size:10px;color:#565243;margin-top:4px}
.mc57-candle-lg i{display:inline-block;width:14px;height:0;border-top:2px dashed #2457a6;vertical-align:middle;margin-right:3px}
.mc57-candle-lg i.hl{border-top:2px solid #c0761a}.mc57-candle-lg i.z{height:8px;border:0;background:rgba(35,130,77,.22)}
.mc57-candle-lg b{color:#1f6b3f}
.dov-spark{cursor:pointer}
.dov-spark.mini{height:26px!important;padding:0 9px!important;overflow:hidden}
.dov-spark.mini>*:not(.lbl){display:none!important}
.dov-spark .lbl::after{content:' ▾';color:#8a877d}
.dov-spark.mini .lbl::after{content:' ▸ タップで表示';font-weight:600;color:#8a877d}
.mc57-breadth-axis{border-top:1px solid #cbc8bd;margin-top:4px;padding:8px 2px 1px;color:#575242;font-size:12px;font-weight:650;line-height:1;font-variant-numeric:tabular-nums}
</style>'''

SCRIPT = r'''
<script id="mc57-candle-script">
(function(){
var IDX=null,SH={},BARS={},RANGE=65,ST=null,CUR=null;
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function money(v){return '$'+Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}
function num(v){return Number(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}
function stLoad(){if(ST)return Promise.resolve(ST);return fetch('chart-data/structure.json',{cache:'no-store'}).then(function(r){return r.ok?r.json():{}}).catch(function(){return {}}).then(function(x){ST=x||{};return ST})}
function chart(tk,n){var el=document.getElementById('mc57-candle');if(!el)return;var a=(BARS[tk]||[]).slice(-n);if(!a.length){el.innerHTML='<div class="mc57-candle-msg">ローソク足データなし</div>';return;}
var s=(ST||{})[tk];var W=Math.max(300,Math.round((el.clientWidth||656)-16)),H=Math.round(Math.min(340,Math.max(240,W*.62))),L=6,R=86,T=10,B=18;
var hi=Math.max.apply(null,a.map(function(x){return x[2]})),lo=Math.min.apply(null,a.map(function(x){return x[3]}));
if(s){hi=Math.max(hi,s.line);lo=Math.min(lo,s.hl)}
var last0=a[a.length-1][4],opt=((window.DET||{})[tk]||{}).opt,ol=[],ofar=[];
if(opt){[['cw','OP上値の壁','#7b3fb3','上値壁'],['pw','OP下値の支え','#0f7d7d','支え'],['gf','OP境目','#8a8577','境目']].forEach(function(k){var v=+opt[k[0]];if(!(v>0))return;var d=v/last0-1;if(Math.abs(d)<=.25){ol.push([v,k[1],k[2],d,k[3]]);hi=Math.max(hi,v);lo=Math.min(lo,v)}else ofar.push(k[1]+' '+money(v))})}
var span=(hi-lo)||1,bw=(W-L-R)/a.length,cw=Math.max(1,Math.min(7,bw*.66)),z=[],tags=[];
function y(v){return T+(hi-v)/span*(H-T-B)}
function xi(d){if(d<a[0][0])return -1;for(var i=0;i<a.length;i++){if(a[i][0]>=d)return i}return -1}
if(s){var hx=xi(s.hld),lx=xi(s.lld),x0=L+(Math.max(lx,0))*bw,xh=L+(Math.max(hx,0))*bw,xe=W-R;
var z0=s.hl+(s.line-s.hl)*.5,z1=s.hl+(s.line-s.hl)*.75;
z.push('<rect x="'+xh.toFixed(1)+'" y="'+y(z1).toFixed(1)+'" width="'+(xe-xh).toFixed(1)+'" height="'+(y(z0)-y(z1)).toFixed(1)+'" fill="rgba(35,130,77,.16)"/>');
z.push('<text x="'+(xh+3).toFixed(1)+'" y="'+((y(z0)+y(z1))/2+3).toFixed(1)+'" font-size="9" font-weight="700" fill="#1f6b3f">好位置</text>');
z.push('<line x1="'+x0.toFixed(1)+'" y1="'+y(s.line).toFixed(1)+'" x2="'+xe+'" y2="'+y(s.line).toFixed(1)+'" stroke="#2457a6" stroke-width="1.4" stroke-dasharray="5 3"/>');
tags.push([y(s.line),'ライン '+num(s.line),'#2457a6',600]);
z.push('<line x1="'+xh.toFixed(1)+'" y1="'+y(s.hl).toFixed(1)+'" x2="'+xe+'" y2="'+y(s.hl).toFixed(1)+'" stroke="#c0761a" stroke-width="1.4"/>');
tags.push([y(s.hl),'HL '+num(s.hl),'#c0761a',600]);
if(lx>=0)z.push('<text x="'+(L+(lx+.5)*bw).toFixed(1)+'" y="'+Math.min(H-B+11,y(s.ll)+12).toFixed(1)+'" text-anchor="middle" font-size="9.5" font-weight="700" fill="#6f6c62">LL</text>');
if(hx>=0)z.push('<text x="'+(L+(hx+.5)*bw).toFixed(1)+'" y="'+Math.min(H-B+11,y(s.hl)+12).toFixed(1)+'" text-anchor="middle" font-size="9.5" font-weight="700" fill="#c0761a">HL</text>')}
for(var m=0;m<ol.length;m++){z.push('<line x1="'+L+'" y1="'+y(ol[m][0]).toFixed(1)+'" x2="'+(W-R)+'" y2="'+y(ol[m][0]).toFixed(1)+'" stroke="'+ol[m][2]+'" stroke-width="1.3" stroke-dasharray="2 3"/>');tags.push([y(ol[m][0]),ol[m][4]+' '+num(ol[m][0]),ol[m][2],600])}
for(var i=0;i<a.length;i++){var x=L+(i+.5)*bw,o=y(a[i][1]),h=y(a[i][2]),l=y(a[i][3]),c=y(a[i][4]),up=a[i][4]>=a[i][1],col=up?'#239a55':'#c64e4e';z.push('<line x1="'+x.toFixed(1)+'" y1="'+h.toFixed(1)+'" x2="'+x.toFixed(1)+'" y2="'+l.toFixed(1)+'" stroke="'+col+'"/>');z.push('<rect x="'+(x-cw/2).toFixed(1)+'" y="'+Math.min(o,c).toFixed(1)+'" width="'+cw.toFixed(1)+'" height="'+Math.max(1,Math.abs(c-o)).toFixed(1)+'" fill="'+col+'"/>')}
var last=a[a.length-1][4];tags.push([y(last),'株価 '+num(last),'#1c1b19',800]);
tags.sort(function(p,q){return p[0]-q[0]});for(var k=1;k<tags.length;k++){if(tags[k][0]-tags[k-1][0]<11)tags[k][0]=tags[k-1][0]+11}
for(var k2=0;k2<tags.length;k2++){z.push('<text x="'+(W-R+3)+'" y="'+(tags[k2][0]+3).toFixed(1)+'" font-size="9.5" font-weight="'+tags[k2][3]+'" fill="'+tags[k2][2]+'">'+tags[k2][1]+'</text>')}
var d0=a[0][0].slice(2,7).replace('-','/'),d1=a[a.length-1][0].slice(2,7).replace('-','/');
var lg='';if(s){var pos=(last-s.hl)/(s.line-s.hl);var ptxt=(last>s.line)?'ライン上抜け':(last<s.hl?'HL割れ':'位置 '+Math.round(pos*100)+'%'+((pos>=.5&&pos<=.75)?' <b>好位置</b>':''));lg='<div class="mc57-candle-lg"><span><i></i>ライン</span><span><i class="hl"></i>HL（割れたら崩れ）</span><span><i class="z"></i>好位置 50〜75%</span><span>'+ptxt+'</span></div>'}
else{lg='<div class="mc57-candle-lg"><span>HL構造なし（安値の切り上げ未確認）</span></div>'}
if(ol.length||ofar.length){var pc=function(d){return (d>=0?'+':'−')+Math.abs(d*100).toFixed(1)+'%'};lg+='<div class="mc57-candle-lg mc57-candle-op">'+ol.map(function(q){return '<span><i style="border-top:2px dotted '+q[2]+'"></i>'+q[1]+' '+money(q[0])+'（'+pc(q[3])+'）</span>'}).join('')+(ofar.length?'<span>範囲外：'+esc(ofar.join('・'))+'</span>':'')+'<span>建玉は前営業日・45日以内の満期</span></div>'}
el.innerHTML='<div class="mc57-candle-h"><b>'+esc(tk)+' ローソク足</b><span class="mc57-candle-btns"><button data-n="65">3M</button><button data-n="130">6M</button><button data-n="260">1Y</button></span></div><svg viewBox="0 0 '+W+' '+H+'">'+z.join('')+'<text x="'+L+'" y="'+(H-3)+'" font-size="9.5" fill="#747167">'+d0+'</text><text x="'+(W-R)+'" y="'+(H-3)+'" text-anchor="end" font-size="9.5" fill="#747167">'+d1+'</text></svg>'+lg;var bs=el.querySelectorAll('button');for(var j=0;j<bs.length;j++){if(+bs[j].getAttribute('data-n')===n)bs[j].classList.add('on');bs[j].onclick=function(){RANGE=+this.getAttribute('data-n');chart(tk,RANGE)}}}
function load(tk){CUR=tk;var el=document.getElementById('mc57-candle');if(!el)return;el.innerHTML='<div class="mc57-candle-msg">ローソク足を読み込み中…</div>';var p=IDX?Promise.resolve(IDX):fetch('chart-data/index.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw Error(r.status);return r.json()}).then(function(x){IDX=x;return x});Promise.all([p.then(function(x){var s=x.ticker_to_shard[tk];if(s===undefined)throw Error('ticker');if(SH[s])return SH[s];return fetch('chart-data/shard-'+String(s).padStart(2,'0')+'.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw Error(r.status);return r.json()}).then(function(q){SH[s]=q;return q})}),stLoad()]).then(function(r){BARS[tk]=r[0][tk]||[];if(CUR===tk)chart(tk,RANGE)}).catch(function(){el.innerHTML='<div class="mc57-candle-msg">ローソク足を取得できませんでした。再度開いてください。</div>'})}
function sparkPref(){try{return localStorage.getItem('mc57_spark_open')==='1'}catch(e){return false}}
function sparkSetup(){var sp=document.getElementById('dov-spark');if(!sp)return;if(!sparkPref())sp.classList.add('mini');else sp.classList.remove('mini');if(!sp.getAttribute('data-tg')){sp.setAttribute('data-tg','1');sp.addEventListener('click',function(e){e.stopPropagation();var open=sp.classList.toggle('mini')?false:true;try{localStorage.setItem('mc57_spark_open',open?'1':'0')}catch(x){}})}}
var old=window.showDet;if(typeof old==='function'){window.showDet=function(tk){old(tk);sparkSetup();load(tk)}}
})();
</script>'''


def substitute_badge(text: str, manifest_path: Path) -> str:
    """Mark the page when part of today's data came from Massive instead of Yahoo."""
    try:
        status = json.loads(manifest_path.read_text(encoding="utf-8")).get("provider_status") or {}
    except Exception:
        return text
    sub = status.get("yahoo_substitute")
    if not sub or 'id="mc57-substitute"' in text:
        return text
    parts = []
    if sub.get("session_calendar"):
        parts.append("営業日判定")
    if sub.get("stock_bars_massive"):
        parts.append(f"個別{int(sub['stock_bars_massive']):,}銘柄")
    if sub.get("mc57_etfs_massive"):
        parts.append(f"MC57 ETF {len(sub['mc57_etfs_massive'])}本")
    market = sub.get("market_inputs") or {}
    if market.get("massive") or market.get("tradingview"):
        parts.append(f"市場指標{len(market.get('massive', [])) + len(market.get('tradingview', []))}本")
    detail = "・".join(parts) or "一部"
    badge = ('<span id="mc57-substitute" title="Yahoo取得失敗のため当日分をMassive（分割調整・配当未調整）'
             '等で代替" style="margin-left:8px;padding:1px 6px;border-radius:6px;font-size:11px;'
             'font-weight:700;background:#fff3cd;color:#7a5200;border:1px solid #e6c46a">'
             f'Massive代替：{detail}</span>')
    anchor = '</div></header>'
    return text.replace(anchor, badge + anchor, 1) if anchor in text else text


def provisional_badge(text: str, manifest_path: Path) -> str:
    """Mark a provisional (Yahoo) morning publication until the Massive retry confirms it."""
    try:
        status = json.loads(manifest_path.read_text(encoding="utf-8")).get("provider_status") or {}
    except Exception:
        return text
    if status.get("publication_state") != "provisional" or 'id="mc57-provisional"' in text:
        return text
    short = int(status.get("universe_shortfall") or 0)
    target = status.get("universe_target")
    detail = (f"・銘柄{int(target) - short:,}/{int(target):,}" if short and target else "")
    retry = status.get("massive_confirmation", "scheduled") != "unavailable"
    label = "速報（午後にMassiveで照合）" if retry else "速報（Massive照合なし）"
    title = ("Massiveの当日データが出る前の速報。日本時間の午後の再取得で、ブレッドスなどをMassiveの当日データに切り替え、"
             "株価（Yahoo）をMassiveと照合して確定します" if retry
             else "Massiveの当日データが出る前の速報。Massiveの鍵がないため、午後の照合・確定はありません")
    badge = (f'<span id="mc57-provisional" title="{title}"'
             ' style="margin-left:8px;padding:1px 6px;border-radius:6px;font-size:11px;font-weight:700;'
             'background:#eef4ff;color:#1f4fa8;border:1px solid #9db8e8">'
             f'{label}{detail}</span>')
    anchor = '</div></header>'
    return text.replace(anchor, badge + anchor, 1) if anchor in text else text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", default="source-mc57.html")
    ap.add_argument("--ohlcv", default="work/ohlcv.csv")
    ap.add_argument("--chart-dir", default="chart-data")
    ap.add_argument("--session", required=True)
    ap.add_argument("--themes", default="data/theme_membership.json")
    args = ap.parse_args()
    html_path, csv_path, chart_dir = Path(args.html), Path(args.ohlcv), Path(args.chart_dir)
    frame = pd.read_csv(csv_path, usecols=["ticker", "date", "open", "high", "low", "close", "volume"])
    frame["ticker"] = frame["ticker"].astype(str).str.upper()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    for c in ("open", "high", "low", "close", "volume"):
        frame[c] = pd.to_numeric(frame[c], errors="coerce")
    frame = frame[frame["date"].notna() & (frame["date"] <= pd.Timestamp(args.session))]
    cards = breadth_cards(frame)
    meta = write_candle_shards(frame, chart_dir, args.session)
    from swing_screener import write_structure
    try:
        print(f"candle structure overlay: {write_structure(frame, chart_dir / 'structure.json')} tickers", flush=True)
    except Exception as exc:  # display-only
        print(f"candle structure overlay skipped: {exc!r}", flush=True)

    text = html_path.read_text(encoding="utf-8")
    anchor = '<div class="card"><div class="chd"><h2>売買代金 参加度（200日平均比）'
    if anchor not in text:
        raise RuntimeError("volume participation anchor not found")
    text = text.replace(anchor, cards + anchor, 1)
    spark = '<div id="dov-spark" class="dov-spark empty"></div>'
    if spark not in text:
        raise RuntimeError("ticker detail spark anchor not found")
    text = text.replace(spark, spark + '<div id="mc57-candle" class="mc57-candle"><div class="mc57-candle-msg">銘柄をタップするとローソク足を表示します。</div></div>', 1)
    text = text.replace('</head>', STYLE + '</head>', 1)
    text = text.replace('</body>', SCRIPT + '</body>', 1)
    from market_internals_ui import apply_html
    text = apply_html(text, html_path.resolve().parent)
    from dashboard_fixes import apply
    text = apply(text, html_path.resolve().parent)
    from theme_gate import apply as apply_theme_gate
    text = apply_theme_gate(text, frame, Path(args.themes))
    from swing_screener import apply as apply_swing_screener
    from options_walls import fetch_walls
    from swing_screener import regime_from_market
    import tqqq_rule
    try:  # TQQQ rule ledger first: its 大底フル sets the sleeve share every card below publishes
        tqqq_rule.update_ledger(html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"TQQQ rule skipped: {exc!r}", flush=True)
    try:  # 底アラート ledger (display only)
        import bottom_alert
        bottom_alert.update_ledger(html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"bottom alert skipped: {exc!r}", flush=True)
    try:  # 底値チェック ledger (display only; MRI rows from the MRI site)
        import bottom_check
        bottom_check.update_ledger(html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"bottom check skipped: {exc!r}", flush=True)
    # after the ledgers: the 守りモード check reads today's 大底フル from the TQQQ ledger
    regime = regime_from_market(html_path.resolve().parent / "data" / "market_inputs.json", args.session)
    import breakout_health
    try:
        health = breakout_health.compute(frame)
        print(f"breakout health: {None if not health else health['value']} ({None if not health else health['n']} signals)", flush=True)
    except Exception as exc:  # display-only
        print(f"breakout health skipped: {exc!r}", flush=True)
        health = None
    text = breakout_health.apply_daily(text, health, regime)
    import trend_leaders
    try:  # Themes tab card + ledger; display only, never blocks publication
        text = trend_leaders.run(text, frame, args.session, html_path.resolve().parent, health)
    except Exception as exc:
        print(f"trend leaders skipped: {exc!r}", flush=True)
    from pickup_watch import apply as apply_pickup_watch
    text = apply_pickup_watch(text, frame, regime=regime)  # separate watch card, below the swing card
    from earnings_gate import fetch as fetch_earnings
    text = apply_swing_screener(text, frame, walls_fn=fetch_walls, regime=regime, health=health, earn_fn=fetch_earnings)
    import option_layout
    try:  # Setups card fed by the walls fetched above; display + ledger only
        text = option_layout.run(text, frame, args.session, html_path.resolve().parent, walls_fn=fetch_walls)
    except Exception as exc:
        print(f"option layout skipped: {exc!r}", flush=True)
    import etf_walls
    try:  # SOXL/TQQQ/QQQ walls: ledger only (weekly study), never blocks publication
        etf_walls.run(html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"etf walls skipped: {exc!r}", flush=True)
    from rules_tab import apply as apply_rules_tab
    text = apply_rules_tab(text, regime=regime, health=health)
    import tqqq_rule
    import track_record
    try:  # display + ledger only; never blocks publication
        text = track_record.run(text, frame, args.session, html_path.resolve().parent)
    except Exception as exc:
        print(f"track record skipped: {exc!r}", flush=True)
    try:  # top card: needs the forward record's stock share, so after track_record
        text = tqqq_rule.render_only(text, html_path.resolve().parent,
                                     breakout_health.allocation(health, regime, args.session)[0], args.session)
    except Exception as exc:
        print(f"TQQQ card skipped: {exc!r}", flush=True)
    import ipo_base
    try:  # watch only; never blocks publication
        root = html_path.resolve().parent
        ipo_base.update_listings(frame, root)
        ipo_res = ipo_base.scan(frame, ipo_base.load_listings(root), args.session)
        ipo_led = ipo_base.record_and_advance(ipo_base.load_ledger(root), ipo_res, frame, args.session,
                                              track_record.qqq_bars(root / "data" / "market_inputs.json"))
        ipo_base.save_ledger(ipo_led, root)
        text = ipo_base.apply(text, ipo_res, regime, ipo_base.ledger_summary(ipo_led))
    except Exception as exc:
        print(f"IPO watch skipped: {exc!r}", flush=True)
    import rsline_lead
    try:  # watch only; never blocks publication
        text = rsline_lead.run(text, frame, args.session, html_path.resolve().parent, regime)
    except Exception as exc:
        print(f"RS line leaders skipped: {exc!r}", flush=True)
    import bagger_watch
    try:  # watch only; never blocks publication
        text = bagger_watch.run(text, frame, args.session, html_path.resolve().parent, regime)
    except Exception as exc:
        print(f"bagger watch skipped: {exc!r}", flush=True)
    import audit_display
    text = audit_display.apply(text, html_path.resolve().parent, args.session)
    try:  # 今回の下げの分解 (Market tab); display only, never blocks publication
        import decline_anatomy
        text = decline_anatomy.run(text, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"decline anatomy skipped: {exc!r}", flush=True)
    try:  # 局面チェック (above the decline card; uses the public series the decline card just refreshed)
        import phase_check
        text = phase_check.run(text, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"phase check skipped: {exc!r}", flush=True)
    try:  # FTDの騙しチェック (inside the FTD card); display only
        import ftd_check
        text = ftd_check.run(text, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"ftd check skipped: {exc!r}", flush=True)
    try:  # 予測の答え合わせ (records what the cards above state, checks it later); display only
        import prediction_log
        text = prediction_log.run(text, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"prediction log skipped: {exc!r}", flush=True)
    try:  # F1〜F3の推移 (inside the レジーム警戒灯 card); display only
        import regime_history
        text = regime_history.run(text, html_path.resolve().parent, csv_path, args.session)
    except Exception as exc:
        print(f"regime history skipped: {exc!r}", flush=True)
    try:  # 過熱セクターの目印 under the swing screener (display + tracking log only)
        import sector_heat
        text = sector_heat.run(text, frame, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"sector heat skipped: {exc!r}", flush=True)
    try:  # 高値圏の目印 under it (display only; marks come from the public signal ledger)
        import high_zone
        text = high_zone.run(text, frame, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"high zone skipped: {exc!r}", flush=True)
    try:  # SNS用の画像カード on the Publish tab (from the states stored above)
        import post_cards
        text = post_cards.run(text, html_path.resolve().parent, args.session, health)
    except Exception as exc:
        print(f"post cards skipped: {exc!r}", flush=True)
    try:  # 青の地図 tab: up-trend stocks and themes (display only; reads the gate post_cards just stored)
        import blue_map
        text = blue_map.run(text, frame, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"blue map skipped: {exc!r}", flush=True)
    try:  # RS tab: RS線の更新 (display only; state written by blue_map.run just above)
        import rsline_map
        text = rsline_map.rerender(text, html_path.resolve().parent)
    except Exception as exc:
        print(f"RS line map skipped: {exc!r}", flush=True)
    try:  # ステージ tab: Weinstein stages of the Nasdaq-100 and the site's other lists (display only; after 青の地図)
        import stage_map
        text = stage_map.run(text, frame, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"stage map skipped: {exc!r}", flush=True)
    try:  # Themes tab: 横断テーマ (PQC, neoclouds, space ...; display only; uses the stages above)
        import cross_themes
        text = cross_themes.run(text, frame, html_path.resolve().parent, args.session, Path(args.themes))
    except Exception as exc:
        print(f"cross themes skipped: {exc!r}", flush=True)
    try:  # Narrative tab: fixed story ledger, price-only stages, Positions x stories (display + ledger only)
        import narrative_tab
        text = narrative_tab.run(text, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"narrative tab skipped: {exc!r}", flush=True)
    try:  # notice when an added card missed this close
        import display_health
        text = display_health.apply(text, html_path.resolve().parent)
    except Exception as exc:
        print(f"display health skipped: {exc!r}", flush=True)
    try:  # fold the explanations and internal notes on every tab (screenshot-clean)
        import explain_fold
        text = explain_fold.apply(text)
    except Exception as exc:
        print(f"explain fold skipped: {exc!r}", flush=True)
    try:  # ⛶ full-screen button on every card (SNS screenshots)
        import card_share
        text = card_share.apply(text)
    except Exception as exc:
        print(f"card share skipped: {exc!r}", flush=True)
    try:  # phone notices for changes in the cards above (the workflow's market_alert job posts them)
        import market_alerts
        market_alerts.run(text, html_path.resolve().parent, args.session)
    except Exception as exc:
        print(f"market alerts skipped: {exc!r}", flush=True)
    from archive_tab import apply as apply_archive_tab
    text = apply_archive_tab(text)  # Core 12 / old W30 rule -> アーカイブ tab (display only)
    from setups_curate import apply as curate_setups
    text = curate_setups(text)  # Setups keeps the validated sections; the rest -> アーカイブ
    from rotation_split import apply as apply_rotation_split
    text = apply_rotation_split(text)  # Rotation -> Rotation (資金の流れ) + Themes (display only)
    import legacy_archive
    text = legacy_archive.run(text, html_path.resolve().parent)  # NQ signal / SOXL cards -> アーカイブ
    text = substitute_badge(text, html_path.resolve().parent / "latest-manifest.json")
    text = provisional_badge(text, html_path.resolve().parent / "latest-manifest.json")
    import naming
    text = naming.apply(text)  # reader-facing names (MC57 -> マーケットパルス etc.), text only
    import design_system
    text = design_system.apply(text, html_path.resolve().parent)  # one visual system (last stylesheet)
    html_path.write_text(text, encoding="utf-8")
    print(json.dumps({"session_date": args.session, "ticker_count": meta["ticker_count"],
                      "cards": ["50MA participation", "52-week new highs minus new lows"],
                      "candle_route": "independent sharded JSON"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
