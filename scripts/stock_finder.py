"""検索 (own tab, display only): filter every stock by chart conditions, and check one name against them.

The rows are written once per refresh to chart-data/finder.json and filtered in the browser.  Definitions follow the swing
screener and the RS tab (trend template, completed weekly SAR, 10/50-day range, RS line = close / SPY at its 252-session high).
売り抜け = sessions in the last 25 that closed down 0.2% or more on volume above both the day before and the 50-day average.

The presets come from research/finder-2026-12 (13 years of daily bars, current listings, next-open entry, -8% stop, exit after a
close under the 21EMA of lows, Rakuten fees 0.495% a side): being near the 21EMA or stacking shape conditions did not help on its
own; a main-stock filter (dollar volume top 5%, RS189 top 10%) with a strong RS line and few distribution days did.
Never changes the swing rules, 本命 or publication logic; nothing here is an entry signal.
"""
from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

TAB_ID, STYLE_ID, DATA = "t-find", "finder-style", "chart-data/finder.json"
NAV = "<!-- FINDER_NAV_START -->", "<!-- FINDER_NAV_END -->"
SEC = "<!-- FINDER_START -->", "<!-- FINDER_END -->"
MIN_BARS, DIST_LEN, ER_DAYS = 60, 25, 7
COLS = ("t", "px", "dv", "rs", "rs63", "age", "gap", "tt", "sar", "vc", "vd", "e21", "atr", "dist", "chg", "adr", "surge", "er", "sec",
        "sth", "ud", "low", "liq", "mark", "th")

# key, label, group, [(value, text), ...]; the value is read by TEST in the script
FIELDS = (
    ("dv", "売買代金", "強さ", ((5, "上位5%"), (10, "上位10%"), (20, "上位20%"), (50, "上位50%"))),
    ("rs", "RS189", "強さ", ((10, "上位10%"), (20, "上位20%"), (30, "上位30%"))),
    ("rs63", "RS63", "強さ", ((10, "上位10%"), (20, "上位20%"), (30, "上位30%"))),
    ("age", "RS線の更新", "強さ", ((0, "今日"), (4, "5日以内"), (19, "20日以内"), (59, "60日以内"))),
    ("gap", "RS線の高値から", "強さ", ((3, "3%以内"), (5, "5%以内"), (10, "10%以内"))),
    ("surge", "10日以内に20日で+30%", "強さ", ((1, "あり"),)),
    ("tt", "トレンドテンプレ", "形", ((1, "通過"),)),
    ("sar", "週足SAR", "形", ((1, "上昇"),)),
    ("vc", "値幅の縮小（10日÷50日）", "形", ((.9, "0.9以下"), (.8, "0.8以下"), (.7, "0.7以下"))),
    ("vd", "出来高の減り（5日÷50日）", "形", ((.9, "0.9以下"), (.7, "0.7以下"))),
    ("e21", "21EMAとの距離", "形", (("3", "0〜+3%"), ("5", "−1〜+5%"), ("a", "上下1ATR以内"), ("u", "上"))),
    ("adr", "1日の値幅（20日平均）", "形", (("m", "3.5〜8%"), ("s", "3.5%未満"))),
    ("low", "52週安値から", "形", ((100, "+100%以上"), (30, "+30%以上"))),
    ("dist", "売り抜け（25日）", "見送り", ((1, "1日以下"), (3, "3日以下"))),
    ("ud", "UD比", "見送り", ((1.4, "1.4未満"),)),
    ("chg", "当日の上げ", "見送り", ((3, "+3%未満"),)),
    ("er", "決算", "見送り", ((ER_DAYS, "7営業日以内を除く"),)),
)
# research/finder-2026-12: trades, win rate, average after fees, PF, PF 2014-20 / 2021-26
PRESETS = (
    ("line", "主役株×RS線", {"dv": 5, "rs": 10, "tt": 1, "gap": 3, "dist": 3},
     (560, 33, 2.16, 1.49, 1.42, 1.53, "9/13"), "売買の中心にいる強い株で、RS線が高値から3%以内。プラスの年が一番多い基本形。"),
    ("surge", "急騰→静けさ", {"surge": 1, "rs42": 10, "dv": 20, "sar": 1, "vc": .9, "vd": .9, "ma": 1, "ud": 1.4, "chg": 3},
     (296, 36, 5.54, 2.24, 3.21, 1.86, "8/12"), "20日で+30%以上の急騰から10日以内に、値幅も出来高も縮んだ形。成績は一番良いが、少数の大勝ちに頼る。"),
    ("main", "主役株の静けさ", {"dv": 5, "rs": 10, "age": 19, "tt": 1, "sar": 1, "vc": .9, "dist": 3},
     (393, 32, 1.97, 1.51, 1.20, 1.71, "6/13"), "主役株が、RS線を更新した後に静かになった形。良い年と悪い年の差が大きい。"),
    ("pullmain", "21EMAの押し×主役株", {"dv": 5, "rs": 10, "age": 19, "tt": 1, "sar": 1, "vc": .9, "e21": "5", "dist": 3},
     (277, 30, .99, 1.27, 1.52, 1.10, "6/13"), "上の形で、21EMAの近くまで待ったもの。待たない形より成績は下がる。"),
    ("pull", "21EMAの押し（全銘柄）", {"age": 19, "tt": 1, "sar": 1, "vc": .9, "e21": "5"},
     (11909, 26, -.65, .79, .80, .78, "3/13"), "RS線更新・テンプレ・週足SAR・縮小・21EMAの近く。これだけでは手数料に負ける。監視リスト用。"),
)
PERIOD = "2014〜2026年"


def _e(s) -> str:
    return html.escape(str(s), quote=True)


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- rows (daily refresh)
def weekly_sar(h: pd.DataFrame, l: pd.DataFrame, c: pd.DataFrame) -> dict[str, bool]:
    from swing_screener import weekly_sar_state
    return {t: bool(weekly_sar_state(h[t], l[t], c[t])[0]) for t in c.columns}


def compute(frame: pd.DataFrame, det: dict, session: str, spy: pd.Series, marks: dict | None = None,
            earnings: dict | None = None, themes: dict | None = None, gate: bool | None = None) -> dict | None:
    """One row per stock that traded on ``session``; ranks are among liquid names as elsewhere on the site."""
    import rsline_map
    from earnings_gate import sessions_until
    from swing_screener import _pct_rank, _pivot, _states
    from datetime import date
    w = _pivot(frame)
    c, h, l, v = w["close"], w["high"], w["low"], w["volume"]
    if c.empty or str(c.index[-1].date()) != session or len(c) < 253:
        return None
    keep = c.columns[c.iloc[-1].notna() & (c.notna().sum() >= MIN_BARS)]
    c, h, l, v = (x[keep] for x in (c, h, l, v))
    s = _states(c, h, l, v)(-1)
    p = rsline_map.panel(frame[frame["ticker"].isin(keep)], spy)
    new, gap = (p[k].reindex(columns=keep) for k in ("new", "gap"))
    chg = c / c.shift(1) - 1
    v50 = v.rolling(50, min_periods=40).mean()
    dist = ((chg <= -.002) & (v > v.shift(1)) & (v > v50)).tail(DIST_LEN).sum()
    tr = np.maximum(h - l, np.maximum((h - c.shift(1)).abs(), (l - c.shift(1)).abs()))
    atr = tr.rolling(14).mean().iloc[-1]
    e21 = c.ewm(span=21, adjust=False).mean().iloc[-1]
    surge = (c / c.shift(20) - 1 >= .3).tail(10).any()
    r42 = _pct_rank(c.iloc[-1] / c.iloc[-43] - 1, s["liquid"])
    s200 = c.rolling(200).mean().iloc[-1]
    sar = weekly_sar(h, l, c)
    secs, sths, names = [], [], []
    rows = []

    def num(x, nd: int = 1):
        return round(float(x), nd) if x is not None and x == x and math.isfinite(x) else None

    def idx(pool: list, value: str) -> int:
        if value not in pool:
            pool.append(value)
        return pool.index(value)
    for t in keep:
        d = det.get(t) or {}
        hits = np.flatnonzero(new[t].to_numpy(bool)[-60:])
        er = (earnings or {}).get(t)
        rows.append([
            t, num(c[t].iloc[-1], 2), num(100 - s["dv_pct"][t]), num(100 - s["rs189_pct"][t]), num(100 - s["rs63_pct"][t]),
            int(59 - hits[-1]) if len(hits) and len(new) >= 60 else None, num(abs(100 * gap[t].iloc[-1])), int(bool(s["tt"][t])), int(sar[t]),
            num(s["vc"][t], 2), num(s["vdry"][t], 2), num(100 * (c[t].iloc[-1] / e21[t] - 1)), num((c[t].iloc[-1] - e21[t]) / atr[t], 2),
            int(dist[t]), num(100 * chg[t].iloc[-1]), num(100 * s["adr20"][t]), int(bool(surge[t])),
            sessions_until(session, date.fromisoformat(er["r"])) if er else None,
            idx(secs, re.sub(r"^\d+\.\s*", "", str(d.get("sec") or "")) or "その他"), idx(sths, str(d.get("sth") or "") or "—"),
            num(s["udvr"][t], 2), num(100 * s["above_low"][t], 0), int(bool(s["liquid"][t])), (marks or {}).get(t) or "",
            [idx(names, x) for x in (themes or {}).get(t, [])], num(100 - r42[t]),
            int(bool(c[t].iloc[-1] > s["ma50"][t] and c[t].iloc[-1] > s200[t]))])
    return {"schema": "finder.1", "session": session, "gate": gate, "cols": [*COLS, "rs42", "ma"], "secs": secs, "sths": sths,
            "themes": names, "earnings": bool(earnings), "rows": rows}


# ---------------------------------------------------------------- the tab
JS = r"""(function(){
var B=document.getElementById('t-find'),F=__FIELDS__,P=__PRESETS__,D=null,S={},pre='line',sort='rs',shown=40,loading=0;
var $=function(q){return B.querySelector(q)},esc=function(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
var pc=function(v,n){return v==null?'—':(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(n==null?1:n)+'%'};
var T={dv:function(r,v){return r.dv!=null&&r.dv<=v},rs:function(r,v){return r.rs!=null&&r.rs<=v},rs63:function(r,v){return r.rs63!=null&&r.rs63<=v},rs42:function(r,v){return r.rs42!=null&&r.rs42<=v},
age:function(r,v){return r.age!=null&&r.age<=v},gap:function(r,v){return r.gap!=null&&r.gap<=v},surge:function(r){return !!r.surge},tt:function(r){return !!r.tt},sar:function(r){return !!r.sar},ma:function(r){return !!r.ma},
vc:function(r,v){return r.vc!=null&&r.vc<=v},vd:function(r,v){return r.vd!=null&&r.vd<=v},
e21:function(r,v){return r.e21!=null&&(v==='3'?r.e21>=0&&r.e21<=3:v==='5'?r.e21>=-1&&r.e21<=5:v==='a'?r.atr!=null&&Math.abs(r.atr)<=1:r.e21>=0)},
adr:function(r,v){return r.adr!=null&&(v==='m'?r.adr>=3.5&&r.adr<=8:r.adr<3.5)},low:function(r,v){return r.low!=null&&r.low>=v},dist:function(r,v){return r.dist<=v},
ud:function(r,v){return r.ud!=null&&r.ud<v},chg:function(r,v){return r.chg!=null&&r.chg<v},er:function(r,v){return r.er==null||r.er>v}};
var EX={rs42:['42日の上昇率','上位10%'],ma:['50日線・200日線','どちらも上']};
function lab(k,v){if(EX[k])return EX[k];var f=F.filter(function(x){return x[0]===k})[0],o=f[3].filter(function(x){return String(x[0])===String(v)})[0];return[f[1],o?o[1]:v]}
function fails(r){return Object.keys(S).filter(function(k){return !T[k](r,S[k])})}
function val(r,k){return{dv:r.dv==null?'流動性不足':'上位'+Math.max(1,Math.ceil(r.dv))+'%',rs:r.rs==null?'—':'上位'+Math.max(1,Math.ceil(r.rs))+'%',rs63:r.rs63==null?'—':'上位'+Math.max(1,Math.ceil(r.rs63))+'%',rs42:r.rs42==null?'—':'上位'+Math.max(1,Math.ceil(r.rs42))+'%',
age:r.age==null?'60日なし':r.age?r.age+'日前':'今日',gap:r.gap==null?'—':(r.gap?'−':'')+r.gap+'%',surge:r.surge?'あり':'なし',tt:r.tt?'通過':'外',sar:r.sar?'上昇':'下降',ma:r.ma?'上':'割れ',vc:r.vc==null?'—':r.vc.toFixed(2),vd:r.vd==null?'—':r.vd.toFixed(2),
e21:pc(r.e21),adr:r.adr==null?'—':r.adr+'%',low:r.low==null?'—':'+'+r.low+'%',dist:r.dist+'日',ud:r.ud==null?'—':r.ud.toFixed(2),chg:pc(r.chg),er:r.er==null?(D.earnings?'予定なし・不明':'取得できず'):r.er+'営業日後'}[k]}
function load(){if(D||loading)return;loading=1;fetch('chart-data/finder.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){
d.rows=d.rows.map(function(a){var o={};d.cols.forEach(function(c,i){o[c]=a[i]});return o});D=d;
$('#fd-sec').insertAdjacentHTML('beforeend',d.secs.map(function(s,i){return[s,i]}).sort(function(a,b){return a[0]<b[0]?-1:1}).map(function(x){return'<option value="s'+x[1]+'">'+esc(x[0])+'</option>'}).join('')+'<optgroup label="横断テーマ">'+d.themes.map(function(s,i){return'<option value="t'+i+'">'+esc(s)+'</option>'}).join('')+'</optgroup>');
$('#fd-gate').innerHTML=(d.gate===true?'<b class="ok">地合いOK</b>':d.gate===false?'<b class="ng">新規停止中</b>　QQQが200日線の下。監視だけにする':'<b>地合い不明</b>')+'<small>'+esc(d.session)+'終値</small>';
$('#fd-gate').className='fd-gate '+(d.gate===false?'ng':d.gate?'ok':'');draw();chk()}).catch(function(){loading=0;$('#fd-n').textContent='データを読み込めませんでした。タブを開き直してください。'})}
function draw(){var i=0;[].forEach.call(B.querySelectorAll('[data-p]'),function(b){b.setAttribute('aria-pressed',b.dataset.p===pre)});
[].forEach.call(B.querySelectorAll('select[data-k]'),function(s){s.value=S[s.dataset.k]==null?'':String(S[s.dataset.k]);s.classList.toggle('on',S[s.dataset.k]!=null)});
var p=P.filter(function(x){return x[0]===pre})[0];
$('#fd-why').innerHTML=p?'<p>'+esc(p[4])+'</p><div class="fd-bt '+(p[3][3]<1?'ng':'')+'"><span>過去の成績</span><b>PF '+p[3][3].toFixed(2)+'</b><span>'+p[3][0].toLocaleString()+'件・勝率'+p[3][1]+'%・平均'+pc(p[3][2],2)+'</span><small>前半 '+p[3][4].toFixed(2)+'／後半 '+p[3][5].toFixed(2)+'・プラスの年 '+p[3][6]+'</small></div>':'<p>自分で選んだ条件。この組み合わせの成績は検証していません。</p>';
$('#fd-on').innerHTML=Object.keys(S).map(function(k){var l=lab(k,S[k]);return'<button type="button" data-x="'+k+'">'+esc(l[0])+' <b>'+esc(l[1])+'</b> ×</button>'}).join('')||'<span class="mut">条件なし</span>';
if(!D)return;var z=$('#fd-sec').value,all=D.rows.filter(function(r){return r.liq&&(!z||(z[0]==='s'?r.sec===+z.slice(1):r.th.indexOf(+z.slice(1))>=0))}),hit=[],one=[];
all.forEach(function(r){var f=fails(r);if(!f.length)hit.push(r);else if(f.length===1){one.push([r,f[0]])}});
var key={rs:function(r){return r.rs==null?999:r.rs},vc:function(r){return r.vc==null?9:r.vc},e21:function(r){return r.e21==null?999:Math.abs(r.e21)},dv:function(r){return r.dv==null?999:r.dv},age:function(r){return r.age==null?999:r.age}}[sort];
hit.sort(function(a,b){return key(a)-key(b)||(a.rs||999)-(b.rs||999)});one.sort(function(a,b){return key(a[0])-key(b[0])||(a[0].rs||999)-(b[0].rs||999)});
$('#fd-n').innerHTML='<b>'+hit.length+'</b>銘柄<small>／対象 '+all.length.toLocaleString()+'</small>';
$('#fd-cp').hidden=!hit.length;$('#fd-cp').dataset.tk=hit.map(function(r){return r.t}).join(',');
$('#fd-l').innerHTML=hit.length?hit.slice(0,shown).map(function(r){return row(r)}).join('')+(hit.length>shown?'<button type="button" class="fd-m" id="fd-more">残り'+(hit.length-shown)+'銘柄も見る</button>':''):'<p class="mut">全部を満たす銘柄はありません。下の「あと1つ」を見るか、条件を1つ外してください。</p>';
$('#fd-one').innerHTML='<summary>あと1つで入る銘柄（'+one.length+'）</summary>'+one.slice(0,30).map(function(x){return row(x[0],x[1])}).join('');$('#fd-one').hidden=!Object.keys(S).length||!one.length}
function row(r,miss){var n=function(k,l,bad){return'<span class="'+(bad?'bad':'')+'"><small>'+l+'</small>'+esc(val(r,k))+'</span>'};
return'<div class="fd-r" data-tkone="'+esc(r.t)+'"><div class="h"><b>'+esc(r.t)+'</b>'+(r.mark?'<em class="m">'+esc(r.mark)+'</em>':'')+(r.er!=null&&r.er<=__ER__?'<em class="e">決算'+r.er+'日</em>':'')+(miss?'<em class="x">足りない：'+esc(lab(miss,S[miss])[0])+' '+esc(val(r,miss))+'</em>':'')+'<i>'+esc(D.sths[r.sth])+'</i></div>'
+'<div class="v">'+n('rs','RS189')+n('age','RS線更新')+n('e21','21EMA')+n('vc','値幅',r.vc>.95)+n('dist','売り抜け',r.dist>=4)+'</div></div>'}
function chk(){var q=$('#fd-t').value.trim().toUpperCase().replace(/^\$/,''),o=$('#fd-c');if(!q){o.innerHTML='';return}if(!D){load();return}
var r=D.rows.filter(function(x){return x.t===q})[0];if(!r){o.innerHTML='<p class="mut">'+esc(q)+' はデータにありません（上場60日未満、または対象外）。</p>';return}
var main=r.dv!=null&&r.dv<=5&&r.rs!=null&&r.rs<=10,L=[
['地合い',D.gate===true,D.gate===true?'QQQが200日線の上':D.gate===false?'新規停止中':'不明',1],['10ドル以上・売買代金',!!r.liq,r.px<10?'10ドル未満':r.liq?'十分':'売買代金が少ない',1],['トレンドテンプレ',!!r.tt,val(r,'tt'),1],
['決算まで8営業日以上',r.er==null||r.er>__ER__,val(r,'er'),1],['主役株（代金5%・RS189 10%）',main,'代金'+val(r,'dv')+'・RS'+val(r,'rs'),0],['売り抜け3日以下',r.dist<=3,val(r,'dist'),0],['週足SAR上昇',!!r.sar,val(r,'sar'),0],
['RS線が高値から3%以内',r.gap!=null&&r.gap<=3,val(r,'gap'),0],['値幅の縮小0.9以下',r.vc!=null&&r.vc<=.9,val(r,'vc'),0],['当日+3%未満',r.chg!=null&&r.chg<3,val(r,'chg'),0]];
var sg=P.filter(function(x){return x[0]==='surge'})[0][2],quiet=Object.keys(sg).every(function(k){return T[k](r,sg[k])}),
stop=L.slice(1).filter(function(x){return x[3]&&!x[1]&&!(quiet&&x[0]==='トレンドテンプレ')}),soft=L.filter(function(x){return !x[3]&&!x[1]});
var v=stop.length?['見送り','ng',stop.map(function(x){return x[0]+'：'+x[2]}).join('、')]:quiet?['候補','ok','「急騰→静けさ」の形']:!main?['見送り寄り','mid','形が良くても、主役株でない株は手数料に負けやすい']:r.dist>=4?['見送り寄り','mid','主役株でも、売り抜けが4日以上は成績が悪い']:soft.length>1?['監視','mid',soft.map(function(x){return x[0]}).join('、')+' が足りない']:['候補','ok','条件がそろっている'];
if(D.gate!==true&&!stop.length){v=['今は買わない','ng',(D.gate===false?'新規停止中':'地合いが不明')+'。銘柄だけ見ると「'+v[0]+'」：'+v[2]]}else if(v[0]==='候補')v[2]+='。最後はチャートと本命ルールで確認';
o.innerHTML='<div class="fd-v '+v[1]+'"><b data-tkone="'+esc(r.t)+'">'+esc(r.t)+'</b><span>'+v[0]+'</span><small>'+esc(v[2])+'</small></div><ul>'+L.map(function(x){return'<li class="'+(x[1]?'y':'n')+'"><span>'+(x[1]?'○':'×')+' '+x[0]+'</span><b>'+esc(x[2])+'</b></li>'}).join('')+'</ul>'
+'<p class="fd-px">終値 '+r.px.toFixed(2)+'　翌朝の寄りが <b>'+(r.px*1.03).toFixed(2)+'</b>（+3%）を超えたら見送りの目安　終値で買えた場合の−8%は <b>'+(r.px*.92).toFixed(2)+'</b></p>'}
function use(id){var p=P.filter(function(x){return x[0]===id})[0];pre=id;S={};Object.keys(p[2]).forEach(function(k){S[k]=p[2][k]});shown=40;keep();draw()}
function keep(){try{localStorage.setItem('finder',JSON.stringify({p:pre,s:S,o:sort}))}catch(e){}}
B.addEventListener('click',function(e){var b=e.target.closest('button');if(!b||!B.contains(b))return;if(b.dataset.p)use(b.dataset.p);else if(b.dataset.x){delete S[b.dataset.x];pre='';keep();draw()}else if(b.id==='fd-more'){shown=9999;draw()}else if(b.id==='fd-clr'){S={};pre='';keep();draw()}else if(b.id==='fd-go')chk()});
B.addEventListener('change',function(e){var s=e.target;if(s.dataset.k){if(s.value==='')delete S[s.dataset.k];else S[s.dataset.k]=isNaN(+s.value)||s.dataset.k==='e21'?s.value:+s.value;pre='';shown=40;keep();draw()}else if(s.id==='fd-sort'){sort=s.value;keep();draw()}else if(s.id==='fd-sec'){shown=40;draw()}});
$('#fd-f').addEventListener('submit',function(e){e.preventDefault();$('#fd-t').blur();chk()});
use('line');try{var k=JSON.parse(localStorage.getItem('finder')||'null');if(k&&k.s&&Object.keys(k.s).every(function(x){return T[x]})){pre=k.p||'';S=k.s;sort=k.o||'rs';if(pre&&P.some(function(x){return x[0]===pre}))use(pre)}}catch(e){}
$('#fd-sort').value=sort;draw();
if(window.IntersectionObserver)new IntersectionObserver(function(x){if(x[0].isIntersecting)load()}).observe(B);else load();
})();"""

STYLE = f"""<style id="{STYLE_ID}">
#t-find button,#t-find select,#t-find input{{font:inherit;color:#1c1b19;-webkit-appearance:none;appearance:none}}#t-find .mut{{color:#6b685e;font-size:12.5px}}#t-find .card p{{font-size:12.5px;line-height:1.6;margin:6px 0}}
#t-find .fd-gate{{border-radius:10px;padding:10px 12px;font-size:13px;background:#efede7;margin-bottom:8px}}#t-find .fd-gate.ng{{background:#f8e7e4}}#t-find .fd-gate.ok{{background:#e2eee4}}#t-find .fd-gate b.ng{{color:#a12d24}}#t-find .fd-gate b.ok{{color:#126b34}}#t-find .fd-gate small{{display:block;color:#6b685e;margin-top:2px}}
#t-find .fd-p{{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:6px 0}}#t-find .fd-p button{{min-height:42px;padding:4px 8px;border:1px solid #cfcbc0;border-radius:9px;background:#f7f6f2;font-size:13px;font-weight:700;cursor:pointer}}#t-find .fd-p button[aria-pressed=true]{{background:#1c1b19!important;color:#fff!important}}
#t-find .fd-bt{{display:flex;flex-wrap:wrap;gap:2px 8px;align-items:baseline;font-size:12px;background:#e2eee4;border-radius:8px;padding:7px 9px;font-variant-numeric:tabular-nums}}#t-find .fd-bt.ng{{background:#f8e7e4}}#t-find .fd-bt b{{font-size:15px}}#t-find .fd-bt small{{color:#6b685e}}
#t-find .fd-on{{display:flex;flex-wrap:wrap;gap:5px;margin:8px 0}}#t-find .fd-on button{{font-size:12px;border:1px solid #cfcbc0;border-radius:14px;background:#fff;padding:5px 9px;cursor:pointer}}
#t-find .fd-e>summary{{font-size:13px;font-weight:700;cursor:pointer;padding:8px 0;color:#2f62c9}}#t-find .fd-e h4{{font-size:12px;color:#6b685e;margin:8px 0 4px}}#t-find .fd-g{{display:grid;grid-template-columns:1fr 1fr;gap:6px}}#t-find .fd-g label{{font-size:11.5px;color:#46443d;min-width:0}}
#t-find select{{display:block;width:100%;min-height:38px;margin-top:2px;padding:0 8px;border:1px solid #cfcbc0;border-radius:8px;background:#f7f6f2;font-size:16px}}#t-find select.on{{border-color:#2f62c9;background:#e6ebf7;font-weight:700}}
#t-find .fd-b{{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:4px 0}}#t-find #fd-n{{font-size:13px;margin-right:auto}}#t-find #fd-n b{{font-size:22px;margin-right:2px}}#t-find #fd-n small{{color:#6b685e}}#t-find .fd-s{{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:6px}}
#t-find .fd-r{{border-top:1px solid #dedbd2;padding:8px 0;cursor:pointer}}#t-find .fd-r .h{{display:flex;flex-wrap:wrap;gap:3px 6px;align-items:baseline}}#t-find .fd-r .h b{{font-size:15px}}#t-find .fd-r i{{font-style:normal;font-size:11.5px;color:#6b685e}}
#t-find .fd-r em{{font-style:normal;font-size:10.5px;font-weight:700;border-radius:5px;padding:1px 6px}}#t-find em.m{{background:#1c1b19;color:#fff}}#t-find em.e{{background:#b5523f;color:#fff}}#t-find em.x{{background:#f6ecd6;color:#855606}}
#t-find .fd-r .v{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:4px;font-size:12.5px;font-weight:600;font-variant-numeric:tabular-nums;margin-top:3px}}#t-find .fd-r small{{display:block;font-size:10.5px;font-weight:400;color:#6b685e}}#t-find .bad{{color:#a12d24}}
#t-find .fd-m{{width:100%;min-height:40px;border:1px solid #cfcbc0;border-radius:9px;background:#f7f6f2;font-size:13px;font-weight:600;cursor:pointer}}#t-find #fd-one{{margin-top:8px;border-top:1px solid #dedbd2}}#t-find #fd-one>summary{{font-size:13px;font-weight:700;cursor:pointer;padding:9px 0;color:#2f62c9}}
#t-find #fd-f{{display:flex;gap:6px;margin:6px 0}}#t-find #fd-t{{flex:1;min-width:0;min-height:42px;border:1px solid #cfcbc0;border-radius:9px;padding:0 10px;background:#fff;font-size:16px;text-transform:uppercase}}#t-find #fd-go{{min-width:76px;border:0;border-radius:9px;background:#1c1b19!important;color:#fff!important;font-weight:700;cursor:pointer}}
#t-find .fd-v{{border-radius:9px;padding:9px 11px;display:flex;flex-wrap:wrap;gap:2px 10px;align-items:baseline}}#t-find .fd-v b{{font-size:17px;cursor:pointer}}#t-find .fd-v span{{font-weight:800;font-size:15px}}#t-find .fd-v small{{flex-basis:100%;font-size:12px;line-height:1.5}}#t-find .fd-v.ng{{background:#f8e7e4}}#t-find .fd-v.ng span{{color:#a12d24}}#t-find .fd-v.mid{{background:#f6ecd6}}#t-find .fd-v.mid span{{color:#855606}}#t-find .fd-v.ok{{background:#e2eee4}}#t-find .fd-v.ok span{{color:#126b34}}
#t-find #fd-c ul{{list-style:none;margin:6px 0;padding:0}}#t-find #fd-c li{{display:flex;justify-content:space-between;gap:8px;font-size:12.5px;border-bottom:1px solid #e6e3da;padding:5px 2px}}#t-find li.y span{{color:#126b34}}#t-find li.n span{{color:#a12d24}}#t-find #fd-c li b{{font-weight:600;text-align:right}}
#t-find .fd-x{{font-size:12px;line-height:1.65;color:#46443d}}#t-find .fd-x summary{{cursor:pointer;color:#6b685e;font-weight:700}}
@media(min-width:900px){{#t-find .fd-p{{grid-template-columns:repeat(5,1fr)}}#t-find .fd-g{{grid-template-columns:repeat(4,1fr)}}}}
</style>"""


def section_html() -> str:
    groups = []
    for g in dict.fromkeys(f[2] for f in FIELDS):
        sel = "".join(f'<label>{_e(l)}<select data-k="{k}"><option value="">指定なし</option>'
                      + "".join(f'<option value="{_e(v)}">{_e(t)}</option>' for v, t in opts) + "</select></label>"
                      for k, l, x, opts in FIELDS if x == g)
        groups.append(f'<h4>{g}</h4><div class="fd-g">{sel}</div>')
    btn = "".join(f'<button type="button" data-p="{p[0]}">{_e(p[1])}</button>' for p in PRESETS)
    js = (JS.replace("__FIELDS__", json.dumps(FIELDS, ensure_ascii=False)).replace("__PRESETS__", json.dumps(PRESETS, ensure_ascii=False))
          .replace("__ER__", str(ER_DAYS)).replace("</", "<\\/"))
    return (
        f'{SEC[0]}<section id="{TAB_ID}"><div class="fd-gate" id="fd-gate">読み込み中…</div>'
        '<div class="card" id="finder-check" data-noxfold="1"><h2>この銘柄どう？</h2><p>Xなどで見かけた銘柄を入れると、買う前の確認が並びます。</p>'
        '<form id="fd-f"><input id="fd-t" placeholder="例：PANW" autocomplete="off" autocapitalize="characters" spellcheck="false" aria-label="ティッカー">'
        '<button type="submit" id="fd-go">調べる</button></form><div id="fd-c" aria-live="polite"></div></div>'
        f'<div class="card" id="finder" data-noxfold="1"><h2>条件で探す</h2><div class="fd-p">{btn}</div><div id="fd-why"></div>'
        f'<div class="fd-on" id="fd-on"></div><details class="fd-e"><summary>条件を変える</summary>{"".join(groups)}'
        '<p><button type="button" class="fd-m" id="fd-clr">条件を全部外す</button></p></details>'
        '<div class="fd-s"><select id="fd-sec" aria-label="分野"><option value="">全分野</option></select><select id="fd-sort" aria-label="並べ替え">'
        '<option value="rs">RS189が高い順</option><option value="vc">値幅が縮んだ順</option><option value="e21">21EMAに近い順</option>'
        '<option value="dv">売買代金が多い順</option><option value="age">RS線の更新が新しい順</option></select></div>'
        '<div class="fd-b"><span id="fd-n">読み込み中…</span><button class="cp" id="fd-cp" hidden onclick="copyTk(event,this)">コピー</button></div>'
        '<div id="fd-l"></div><details id="fd-one" hidden></details></div>'
        '<div class="card" data-noxfold="1"><details class="fd-x"><summary>何が効いて、何が効かなかったか</summary>'
        f'<p>{PERIOD}の日足、今も上場している約1,950銘柄。地合いOKの日に点灯→翌朝の寄りで買い、−8%で損切り、終値が安値21EMAを割ったら翌朝に売り。楽天の手数料（片道0.495%）込み、買い増しなし。</p>'
        '<p><b>効いた</b>：主役株に絞る（PF 0.79→1.05）／主役株の中でRS線が高値から3%以内（1.33）／売り抜け3日以下（1.18、4日以上は0.83）／値幅の縮小（1.24）。</p>'
        '<p><b>足しても効かなかった</b>：21EMAの近さ（主役株で0.95〜0.98）、週足SAR（テンプレ通過の89%が元から上昇）、出来高の減りだけ。形の条件をいくつ重ねても、主役株でなければ手数料に負けました。</p>'
        '<p><b>翌朝の寄り</b>：主役株では、前日終値より+3%を超えて始まった91件がPF 0.68、+1〜3%は1.51。ただし2014〜20年は+3%超も1.27で、時期による差があります。</p>'
        '<p>大きな勝ち上位5件を除くと、PFは主役株×RS線1.28、急騰→静けさ1.78、主役株の静けさ1.18、21EMAの押し×主役株0.91まで下がります。上場廃止の銘柄を含まず、型は数十通りから選んだので、実際はこれより低く見てください。'
        '売り抜け＝直近25日のうち、0.2%以上下げて、出来高が前日と50日平均の両方を上回った日。決算日は未確定のものを含みます。'
        '検索は候補を見つける道具で、買いの合図ではありません。売買はPositionsタブのルールで決めます。</p></details></div>'
        f'<script>{js}</script></section>{SEC[1]}')


def _strip(text: str, pair: tuple[str, str]) -> str:
    return re.sub(re.escape(pair[0]) + r".*?" + re.escape(pair[1]), "", text, flags=re.S)


def rerender(text: str, root: Path) -> str:
    if not (root / DATA).is_file():
        return text
    out = re.sub(rf'<style id="{STYLE_ID}">.*?</style>', "", _strip(_strip(text, NAV), SEC), flags=re.S)
    footer = next((x for x in ("<footer class='disc'>", '<footer class="disc">') if x in out), None)
    if footer is None or "</nav>" not in out:
        print("finder: page anchors not found; tab not inserted", flush=True)
        return text
    nav = f'{NAV[0]}<a class="tabx" href="#{TAB_ID}" onclick="tab(\'{TAB_ID}\',this);return false;">検索</a>{NAV[1]}'
    out = out.replace("</nav>", nav + "</nav>", 1).replace(footer, section_html() + footer, 1)
    return out.replace("</head>", STYLE + "</head>", 1)


def run(text: str, frame: pd.DataFrame, root: Path, session: str) -> str:
    """Daily refresh: write the rows, then (re)insert the tab."""
    import earnings_gate
    import rsline_map
    from rule_refresh import page_det
    spy = rsline_map.spy_line(root)
    if spy is None:
        return rerender(text, root)
    last = frame[frame["date"] == frame["date"].max()]
    try:
        big = sorted(last.loc[last["close"] * last["volume"] >= 5e6, "ticker"])
        earnings = earnings_gate.fetch(big, session)
    except Exception as exc:
        print(f"finder: earnings dates skipped: {exc!r}", flush=True)
        earnings = {}
    themes: dict[str, list[str]] = {}
    for x in _json(root / "seed/cross-themes-state.json").get("themes") or []:
        for m in x["mem"]:
            themes.setdefault(m[0], []).append(x["name"])
    blue = _json(root / "seed/blue-map-state.json")       # its gate line: "1" = QQQ over the 200-day line
    gate = {"1": True, "0": False}.get(str(blue.get("gate") or "")[-1:]) if blue.get("session") == session else None
    st = compute(frame, page_det(text), session, spy, rsline_map.marks(text), earnings, themes, gate)
    if st is None:
        print("finder: not enough history for the session; keeping the stored rows", flush=True)
    else:
        (root / DATA).parent.mkdir(parents=True, exist_ok=True)
        (root / DATA).write_text(json.dumps(st, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"finder: {len(st['rows'])} stocks", flush=True)
    return rerender(text, root)
