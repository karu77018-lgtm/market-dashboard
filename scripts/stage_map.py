"""ステージ分析 (own tab, display only): Weinstein stages of the Nasdaq-100 and of the site's other stock lists.

The stage is the one the stock pop-up already shows (build_dashboard_4.weinstein_stage), so the two never disagree:
  weekly close above / below its 30-week average  x  that average rising / falling against 4 weeks ago
  1 底固め above, falling / 2 上昇 above, rising / 3 天井圏 below, rising / 4 下落 below, falling.
A week is final once its last session has closed (Thursday when Friday is a holiday), as in the swing screener,
青の地図 and TradingView.  Until then the running week is shown separately as 途中.

It never changes MC57, V38, Massive, FRED, the swing rules or publication logic; nothing here is an entry signal.
Local study (2015-2026, 13 weeks ahead, against the same week's average): stage 4 -0.5pt, stage 2 +0.2pt. See STUDY.

Lists: ナスダック100 and S&P500 (membership from the TradingView scan the trend-template card uses), RS189 top 100,
青の銘柄, 候補・監視 (the cards on Positions and Setups), every liquid name, and a list the reader types in, which stays in
that browser.  State: seed/stage-map-state.json (also embedded in the page).  chart-data/stage-weekly.json holds the
weekly closes for the pop-up chart and is only fetched when a stock is tapped.
"""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

TAB_ID, STATE_ID, STYLE_ID = "t-stage", "stage-map-state", "stage-map-style"
SEED, WEEKLY = "seed/stage-map-state.json", "chart-data/stage-weekly.json"
NAV_START, NAV_END = "<!-- STAGE_MAP_NAV_START -->", "<!-- STAGE_MAP_NAV_END -->"
SEC_START, SEC_END = "<!-- STAGE_MAP_START -->", "<!-- STAGE_MAP_END -->"
MIN_PRICE, MIN_DV = 10.0, 20e6     # same floor as 青の地図
MIN_WEEKS, HIST, KEEP = 36, 53, 104
LISTS = (("ndx", "ナス100"), ("spx", "S&P500"), ("lead", "RS上位100"), ("blue", "青の銘柄"), ("watch", "候補・監視"), ("all", "全体"))
WATCH_CARDS = ("mc57-swing-screener", "mc57-pickup-watch", "ipo-base-watch", "rsline-lead", "bagger-watch", "option-layout")
INDEXES = {"ndx": ("SYML:NASDAQ;NDX", 95, 110), "spx": ("SYML:SP;SPX", 480, 520)}
SAME = {"GOOG": "GOOGL"}           # one line per company in the index lists
# mean 13-week return minus the same week's average of liquid names, points; (stage, 2015-26, 2015-20, 2021-26)
STUDY = ((1, -.19, .01, -.34), (2, .18, .23, .16), (3, .62, -.05, 1.02), (4, -.52, -.42, -.58))
NAME = {1: "底固め", 2: "上昇", 3: "天井圏", 4: "下落"}


# ---------------------------------------------------------------- compute (daily refresh)
def weekly_stage(week: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Stage per week x ticker (0 = none yet), the 30-week average, and whether the week may be shown (MIN_WEEKS weeks).

    As in the pop-up, the 31st to 34th week have no average of 4 weeks ago yet and count as rising."""
    ma, age = week.rolling(30).mean(), week.notna().cumsum()
    rising, above = (ma >= ma.shift(4)) | (age <= 34), week > ma
    st = np.where(above & rising, 2, np.where(above, 1, np.where(rising, 3, 4)))
    known = week.notna() & ma.notna() & (age >= 31)
    return pd.DataFrame(np.where(known, st, 0), index=week.index, columns=week.columns), ma, age >= MIN_WEEKS


def weeks_in_stage(st: pd.DataFrame) -> pd.DataFrame:
    a = st.to_numpy()
    n = np.ones(a.shape, int)
    for i in range(1, len(a)):
        n[i] = np.where(a[i] == a[i - 1], n[i - 1] + 1, 1)
    return pd.DataFrame(n, index=st.index, columns=st.columns)


def fetch_members(timeout: float = 25.0) -> dict[str, list[str]]:
    """Index membership; a list of an implausible size is dropped and the stored one stays."""
    out = {}
    for key, (sym, lo, hi) in INDEXES.items():
        try:
            body = json.dumps({"columns": ["name"], "symbols": {"symbolset": [sym]}, "range": [0, 1000]}).encode()
            req = urllib.request.Request("https://scanner.tradingview.com/america/scan", data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (v38-market-dashboard)"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                rows = json.loads(r.read().decode("utf-8")).get("data") or []
            got = sorted({str(x["d"][0]).upper() for x in rows if x.get("d")})
            if lo <= len(got) <= hi:
                out[key] = [t for t in got if SAME.get(t) not in got]
            else:
                print(f"stage map: {key} membership ignored ({len(got)} names)", flush=True)
        except Exception as exc:  # display only
            print(f"stage map: {key} membership skipped: {exc!r}", flush=True)
    return out


def fetch_extra(tickers: list[str], session: str) -> pd.DataFrame | None:
    """Index members outside the site's universe (foreign listings such as ASML), same adjusted daily bars."""
    if not tickers:
        return None
    import yfinance as yf
    d = yf.download(tickers, period="2y", interval="1d", auto_adjust=True, actions=False, progress=False, threads=4, timeout=20,
                    group_by="ticker")
    rows = []
    for t in tickers:
        if t not in d.columns.get_level_values(0):
            continue
        x = d[t].dropna(subset=["Close"])
        x = x[x.index <= pd.Timestamp(session)]
        if len(x) and x.index[-1] == pd.Timestamp(session):
            rows.append(pd.DataFrame({"ticker": t, "date": x.index, "close": x["Close"].to_numpy(), "volume": x["Volume"].to_numpy()}))
    return pd.concat(rows, ignore_index=True) if rows else None


def watch_names(text: str) -> list[str]:
    from trend_leaders import _div_end, _find_div
    out: list[str] = []
    for cid in WATCH_CARDS:
        i = _find_div(text, cid)
        if i >= 0:
            out += re.findall(r'data-tkone="([^"]+)"', text[i:_div_end(text, i)])
    return sorted(set(out))


def _num(v: float) -> float:
    return float(f"{v:.5g}") if abs(v) < 1e4 else round(float(v), 1)


def compute(frame: pd.DataFrame, session: str, lists: dict[str, list[str]], sectors: dict[str, str]) -> tuple[dict, dict] | None:
    from market_calendar import last_session_of_week
    f = frame.dropna(subset=["close"]).drop_duplicates(["date", "ticker"], keep="last")
    c = f.pivot(index="date", columns="ticker", values="close").sort_index()
    v = f.pivot(index="date", columns="ticker", values="volume").sort_index()
    if c.empty or str(c.index[-1].date()) != session:
        return None
    dv = (c * v).tail(50).mean().where(c.tail(50).notna().sum() >= 10)
    last = c.iloc[-1]
    liquid = (last >= MIN_PRICE) & (dv >= MIN_DV)
    if len(c) > 190:
        rs = (last / c.iloc[-190] - 1).where(liquid).dropna().sort_values(ascending=False)
        lists = {**lists, "lead": list(rs.index[:100])}
    want = set(liquid.index[liquid]).union(*[set(x) for x in lists.values()])
    order = [t for t in dv.sort_values(ascending=False, na_position="last").index if t in want]
    week = c[order].resample("W-FRI").last()
    st, ma, shown = weekly_stage(week)
    if len(week) < MIN_WEEKS + 2:
        return None
    n = weeks_in_stage(st)
    final = bool(last_session_of_week(c.index[-1]))
    slope = ma / ma.shift(4) - 1

    def snap(k: int) -> list:
        out = []
        for t in order:
            s = int(st[t].iloc[k]) if shown[t].iloc[k] else 0
            out.append([s, int(n[t].iloc[k]), int(st[t].iloc[k - 1]), round(float(week[t].iloc[k] / ma[t].iloc[k] - 1) * 100, 1),
                        round(float(slope[t].iloc[k]) * 100, 1), _num(ma[t].iloc[k]), _num(week[t].iloc[k])] if s else 0)
        return out

    done = len(week) - 1 if final else len(week) - 2
    day = lambda i: str(c.index[c.index <= week.index[i]][-1].date())  # noqa: E731
    pos = {t: i for i, t in enumerate(order)}
    lists = {**lists, "all": [t for t in order if liquid[t]]}
    sec = sorted({sectors.get(t, "その他") for t in order})
    hist = {}
    for key in ("ndx", "spx", "all"):
        cols = [t for t in lists.get(key, []) if t in pos]
        a = st[cols].where(shown[cols], 0).to_numpy()[:done + 1][-HIST:]
        hist[key] = [[int((r == s).sum()) for s in (1, 2, 3, 4)] for r in a]
    state = {"session": session, "week": day(done), "run": None if final else session, "t": order,
             "s": [sec.index(sectors.get(t, "その他")) for t in order], "sec": sec, "a": snap(done), "b": None if final else snap(done + 1),
             "lists": {k: [pos[t] for t in lists[k] if t in pos] for k, _ in LISTS if lists.get(k)},
             "miss": {k: [t for t in lists.get(k, []) if t not in pos] for k in INDEXES},
             "members": {k: lists[k] for k in INDEXES if lists.get(k)},
             "days": [day(i) for i in range(len(week))][:done + 1][-HIST:], "hist": hist}
    w = week.iloc[-KEEP:]
    weekly = {"session": session, "d": [str(x.date()) for x in w.index],
              "c": {t: [None if pd.isna(x) else _num(x) for x in w[t]] for t in order}}
    return state, weekly


# ---------------------------------------------------------------- the tab
def _sg(v: float) -> str:
    return f"{v:+.1f}pt".replace("-", "−")


def section_html(st: dict) -> str:
    def msec(no: str, title: str, en: str, q: str) -> str:
        return (f'<div class="msec"><div class="msec-l">{no} {title}<span class="msec-en">{en}</span></div>'
                f'<div class="msec-q">{q}</div></div>')

    def card(cid: str, title: str, body: str, note: str = "") -> str:
        return (f'<div class="card" id="{cid}"><h2>{title}</h2>{body}'
                + (f'<details class="sg-note"><summary>説明</summary>{note}</details>' if note else "") + "</div>")
    btn = "".join(f'<button type="button" data-l="{k}">{n}</button>' for k, n in LISTS if k in st["lists"]) + '<button type="button" data-l="mine">自分のリスト</button>'
    pair = "".join('<div class="sg-pair">' + "".join(f'<div class="sg-hd s{a}"><div><small>ステージ{a}</small>{NAME[a]}</div><b id="sg-n{a}"></b></div>' for a in p)
                   + f'<div class="sg-cv p{p[0]}"><svg id="sg-cv{p[0]}" role="img" aria-label="ステージの模式図"></svg></div>'
                   + "".join(f'<div class="sg-ls s{a}" id="sg-l{a}"></div>' for a in p) + "</div>" for p in ((1, 2), (3, 4)))
    rows = "".join(f'<tr class="s{s}"><td>{s} {NAME[s]}</td><td>{_sg(a)}</td><td>{_sg(b)}</td><td>{_sg(c)}</td></tr>' for s, a, b, c in STUDY)
    ctl = (f'<div class="sg-ctl"><div class="sg-tabs" role="group" aria-label="銘柄リスト">{btn}</div>'
           '<div class="sg-when" role="group" aria-label="基準日"><button type="button" data-w="a"></button><button type="button" data-w="b"></button></div>'
           '<div id="sg-mine" hidden><textarea id="sg-in" rows="2" autocapitalize="characters" autocomplete="off" spellcheck="false" '
           'aria-label="ティッカー" placeholder="例：NVDA PLTR HOOD"></textarea><button type="button" id="sg-go">このリストで見る</button>'
           '<p>空白・カンマ・改行のどれで区切ってもOK。この端末のブラウザにだけ保存します。</p></div></div>')
    c1 = card("sg-board", '<span id="sg-t1"></span>', f'<p id="sg-lead"></p><div class="sg-bd">{pair}</div><p class="sg-sub" id="sg-wait"></p>',
              "30週線（週終値の30週平均）より上か下か、線が4週前より上向きか下向きかの4通りで分けています。銘柄をタップしたときの「ステージ」と同じ判定です。"
              "上で上向き＝上昇、上だが線は下向き＝底固め、下だが線は上向き＝天井圏、下で下向き＝下落。"
              "初期・中期・後期は、今のステージに入ってからの週数で、過去の長さをほぼ3等分しています（底固めと天井圏は2週まで／4週まで／5週以上、上昇は7週／21週／22週以上、下落は5週／13週／14週以上）。"
              "週は最後の取引日で確定します（金曜が休場なら木曜）。株価は配当調整ありです。図の銘柄は売買代金の大きい順に3つまで。")
    c2 = card("sg-chg", '<span id="sg-t2"></span>', '<div id="sg-mv"></div>')
    key = '<div class="sg-key">' + "".join(f'<span class="s{s}"><i></i>{NAME[s]}</span>' for s in NAME) + "</div>"
    c3 = card("sg-cmp", "リストごとの内訳", f'<div id="sg-cb"></div>{key}',
              "RS上位100は、株価$10以上・50日平均売買代金$20M以上の銘柄のうち、189日の上昇率が高い100銘柄。青の銘柄は「青の地図」タブと同じ。"
              "候補・監視は、PositionsとSetupsのカードに出ている銘柄。全体は株価$10以上・売買代金$20M以上のすべてです。"
              "RS上位と青は、もともと上がっている銘柄を選んでいるので、上昇が多くなるのは当然です。見るのは前週からの増減です。")
    c4 = card("sg-hist", '<span id="sg-t4"></span>', f'<svg id="sg-mix" role="img" aria-label="週ごとの内訳"></svg><p class="sg-sub" id="sg-tip"></p>{key}',
              "今の構成銘柄で過去もさかのぼって計算しています。途中で外れた銘柄は含みません。")
    c5 = card("sg-sec", '<span id="sg-t5"></span>', f'<div id="sg-sb"></div>{key}')
    c6 = card("sg-study", "ステージだけでは、その後の差は小さい",
              '<p>13週後の値上がり率が、同じ週の全銘柄平均をどれだけ上回ったか（平均）</p><table><tr><th>ステージ</th><th>2015〜26年</th><th>2015〜20年</th><th>2021〜26年</th></tr>'
              + rows + "</table>",
              "株価$10以上・売買代金$20M以上の銘柄で計算。今も上場している銘柄だけなので、上場廃止になった銘柄は含みません。"
              "前半・後半とも向きがそろったのは「上昇」のプラスと「下落」のマイナスだけです。売買の合図ではなく、どこに銘柄が集まっているかを見る表示です。売買はPositionsタブのルールで判断します。上昇の初期・中期・後期をスイングの本命でどう使うかは、Rulesタブの「3. 本命」にあります。")
    pop = ('<div id="sg-pop" hidden><div class="sg-box" role="dialog" aria-modal="true" aria-labelledby="sg-pt"><div class="sg-ph"><b id="sg-pt"></b><span id="sg-ps"></span>'
           '<button type="button" id="sg-px">閉じる</button></div><dl id="sg-pd"></dl><svg id="sg-pv" role="img" aria-label="週終値と30週線"></svg><p class="sg-sub" id="sg-pl"></p>'
           '<p id="sg-pn"></p><button type="button" id="sg-pm">日足など詳しく見る</button></div></div>')
    return (f'{SEC_START}<section id="{TAB_ID}" data-noxfold="1">' + ctl + msec("①", "今どこにいるか", "Stage Board", "銘柄は4つのステージのどこに多いか")
            + c1 + c2 + msec("②", "比べる", "Compare", "ほかのリスト・過去・分野と比べてどうか") + c3 + c4 + c5
            + msec("③", "使い方の目安", "Study", "ステージで成績は変わるか") + c6 + pop + f"<script>{JS}</script></section>{SEC_END}")


JS = r"""(function(){
var D=JSON.parse(document.getElementById('stage-map-state').textContent),$=function(i){return document.getElementById('sg-'+i)},root=document.getElementById('t-stage');
var NM=['','底固め','上昇','天井圏','下落'],PH=['初期','中期','後期'],CUT=[0,[2,4],[7,21],[2,4],[5,13]],LN={ndx:'ナスダック100',spx:'S&P500',lead:'RS上位100',blue:'青の銘柄',watch:'候補・監視',all:'全体',mine:'自分のリスト'};
var C=['','#3d6db8','#17803f','#c98a1b','#b3362c'],T=['','#3a5987','#126b34','#855606','#a12d24'],INK='#1c1b19',MUT='#6b685e',CARD='#f7f6f2',NCH=24;
var pos={};D.t.forEach(function(t,i){pos[t]=i});var cur=D.lists.ndx?'ndx':'all',when='a',open={},mine=[],bad=[];
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return '&#'+c.charCodeAt(0)+';'})}
function md(s){return +s.slice(5,7)+'/'+ +s.slice(8)}
function parse(s){var a=[];bad=[];(s||'').toUpperCase().split(/[^A-Z0-9.\-]+/).forEach(function(t){if(!t)return;if(!(t in pos))t=t in pos?t:t.replace('.','-');if(!(t in pos)&&t.replace('-','.') in pos)t=t.replace('-','.');if(t in pos){if(a.indexOf(pos[t])<0)a.push(pos[t])}else if(bad.indexOf(t)<0)bad.push(t)});return a}
try{var sv=localStorage.getItem('stage-map-mine')||'';$('in').value=sv;mine=parse(sv)}catch(e){}
function rows(){return when==='b'&&D.b?D.b:D.a}
function mem(k){return k==='mine'?mine:D.lists[k]||[]}
function ph(r){return r[1]<=CUT[r[0]][0]?0:r[1]<=CUT[r[0]][1]?1:2}
function ok(k){var R=rows();return mem(k).filter(function(i){return R[i]}).sort(function(a,b){return a-b})}
function cnt(ix,f){var R=rows(),c=[0,0,0,0,0];ix.forEach(function(i){c[R[i][f]]++});return c}
function moved(i){var r=rows()[i];return r[2]&&r[2]!==r[0]}
function sg(v){return v>0?'+'+v:v<0?'−'+ -v:'±0'}
function chip(i){var s=rows()[i][0];return '<button type="button" class="sg-tk s'+s+(moved(i)?' new':'')+'" data-i="'+i+'">'+esc(D.t[i])+'</button>'}
function chips(ix,key){var all=open[key]||ix.length<=NCH+4;return '<div class="sg-chips">'+(all?ix:ix.slice(0,NCH)).map(chip).join('')+(all?'':'<button type="button" class="sg-more" data-o="'+key+'">ほか'+(ix.length-NCH)+'</button>')+'</div>'}
function ss(x){x=Math.max(0,Math.min(1,x));return x*x*(3-2*x)}
function tr(u){return u<2.5?ss(u-.95):1-ss(u-3)}
function pr(u){return tr(u)+.055*(1-Math.abs(u*3%1-.5)*4)}
function mv(u){return u<2.6?ss((u-1.15)/1.05)*.97:.97*(1-ss((u-3.12)/1.05))}
function curve(a){var v=$('cv'+(a+1)),w=v.clientWidth,h=v.clientHeight;if(!w)return;var ix=ok(cur),R=rows(),cw=Math.min(54,w/6-5),ch=23,o='',p='',m='',i;
 function X(u){return (u-a)/2*w}function Y(x){return h-44-x*(h-44-122)}
 for(i=0;i<=120;i++){var u=a+i/60;p+=(i?'L':'M')+X(u).toFixed(1)+' '+Y(pr(Math.min(u,a+1.9999))).toFixed(1);m+=(i?'L':'M')+X(u).toFixed(1)+' '+Y(mv(u)).toFixed(1)}
 o='<path d="'+m+'" fill="none" stroke="'+C[3]+'" stroke-width="3"/><path d="'+p+'" fill="none" stroke="'+INK+'" stroke-width="2" stroke-linejoin="round"/>';
 if(!a)o+='<text x="'+X(1.62)+'" y="'+(Y(mv(1.62))+30)+'" font-size="13" font-weight="700" fill="'+T[3]+'">30週線</text>';
 for(i=0;i<6;i++){var s=a+1+(i/3|0),f=i%3,x=X(a+(i+.5)/3),y=Y(pr(a+(i+.5)/3)),g=ix.filter(function(j){return R[j][0]===s&&ph(R[j])===f}),n=Math.min(3,g.length);
  o+='<text x="'+x+'" y="'+(h-12)+'" text-anchor="middle" font-size="13" fill="'+MUT+'">'+PH[f]+'</text><circle cx="'+x+'" cy="'+y+'" r="4.5" fill="'+CARD+'" stroke="'+C[s]+'" stroke-width="2"/>';
  g.slice(0,n).forEach(function(j,q){var yy=y-12-(n-q)*(ch+3);o+='<g data-i="'+j+'" style="cursor:pointer"><rect x="'+(x-cw/2)+'" y="'+yy+'" width="'+cw+'" height="'+ch+'" rx="5" fill="'+CARD+'" stroke="'+C[s]+'" stroke-width="1.5"/><text x="'+x+'" y="'+(yy+16)+'" text-anchor="middle" font-size="'+(cw<54?11.5:12.5)+'" font-weight="700" fill="'+T[s]+'">'+esc(D.t[j])+'</text></g>'});
  if(g.length>n)o+='<text x="'+x+'" y="'+(y-18-n*(ch+3))+'" text-anchor="middle" font-size="13" fill="'+T[s]+'">ほか'+(g.length-n)+'</text>'}
 v.innerHTML=o}
function bar(c,h){var n=c[1]+c[2]+c[3]+c[4]||1;return '<span class="sg-bar"'+(h?' style="height:'+h+'px"':'')+'>'+[1,2,3,4].map(function(s){var p=c[s]/n*100;return p?'<i style="width:'+p.toFixed(2)+'%;background:'+C[s]+'">'+(p>=11?Math.round(p):'')+'</i>':''}).join('')+'</span>'}
function mix(sel){var H=D.hist[cur],card=$('hist');card.hidden=!H||!H.length;if(card.previousElementSibling&&card.previousElementSibling.className==='cfs-bar')card.previousElementSibling.hidden=card.hidden;if(card.hidden)return;
 $('t4').textContent=LN[cur]+'の1年の推移（%）';var v=$('mix'),w=v.clientWidth,h=v.clientHeight,N=H.length;if(!w)return;if(sel==null)sel=N-1;var b=(w-30)/N,Z=h-22,o='';
 H.forEach(function(c,k){var n=c[0]+c[1]+c[2]+c[3]||1,y=0;[4,3,2,1].forEach(function(s){var q=c[s-1]/n*Z;o+='<rect x="'+(30+k*b)+'" y="'+y+'" width="'+Math.max(1,b-1)+'" height="'+Math.max(0,q-1)+'" fill="'+C[s]+'" opacity="'+(k===sel?1:.78)+'"/>';y+=q});
  var d=D.days[k],m=+d.slice(5,7);if(k&&d.slice(0,7)!==D.days[k-1].slice(0,7)&&m%3===1)o+='<text x="'+(30+k*b)+'" y="'+(h-4)+'" font-size="12" fill="'+MUT+'">'+(m===1?d.slice(0,4)+'年':m+'月')+'</text>'});
 [0,50,100].forEach(function(p){o+='<text x="25" y="'+(Z*(1-p/100)+(p===100?11:p?4:0))+'" text-anchor="end" font-size="12" fill="'+MUT+'">'+p+'</text>'});v.innerHTML=o;
 $('tip').textContent=D.days[sel].replace(/-/g,'/')+'：'+[1,2,3,4].map(function(s){return NM[s]+H[sel][s-1]}).join('・');
 v.onpointermove=v.onpointerdown=function(e){var x=Math.floor((e.clientX-v.getBoundingClientRect().left-30)/b);if(x>=0&&x<N&&x!==sel)mix(x)};v.onpointerleave=function(){mix()}}
function draw(){var R=rows(),ix=ok(cur),c=cnt(ix,0),p=cnt(ix,2),n=ix.length,dt=when==='b'?md(D.run)+'時点・途中':md(D.week)+'の週';
 root.querySelectorAll('[data-l]').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.l===cur)});root.querySelectorAll('[data-w]').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.w===when)});
 $('mine').hidden=cur!=='mine';$('t1').textContent=LN[cur]+'のステージ（'+dt+'）';
 var A=cnt(ok('all'),0),an=ok('all').length||1;
 $('lead').textContent=n?'「上昇」は'+c[2]+'銘柄（'+Math.round(c[2]/n*100)+'%、前週'+p[2]+'）、「下落」は'+c[4]+'銘柄（'+Math.round(c[4]/n*100)+'%、前週'+p[4]+'）。'+(cur==='all'?'':'市場全体では上昇'+Math.round(A[2]/an*100)+'%、下落'+Math.round(A[4]/an*100)+'%。'):'判定できる銘柄がまだありません。';
 for(var s=1;s<5;s++){$('n'+s).textContent=c[s];$('l'+s).innerHTML=PH.map(function(t,f){var g=ix.filter(function(i){return R[i][0]===s&&ph(R[i])===f});return g.length?'<div><h3>'+t+'<span>'+g.length+'</span></h3>'+chips(g,s+'-'+f)+'</div>':''}).join('')}
 var no=mem(cur).filter(function(i){return !R[i]}).map(function(i){return D.t[i]}).concat(cur==='mine'?[]:(D.miss[cur]||[]));
 $('wait').textContent='青い点は前の週からステージが変わった銘柄。'+(no.length?(no.length>12?no.slice(0,12).join('・')+' ほか'+(no.length-12):no.join('・'))+'は上場から日が浅いなどで判定できません。':'')+(cur==='mine'&&bad.length?bad.join('・')+'は対象外か、入力ちがいです（株価$10・売買代金$20M未満の銘柄は入っていません）。':'');
 var mg={};ix.filter(moved).forEach(function(i){var q=''+R[i][2]+R[i][0];(mg[q]=mg[q]||[]).push(i)});var ks=Object.keys(mg).sort(function(a,b){return mg[b].length-mg[a].length});
 $('t2').textContent='ステージが変わった銘柄（'+ks.reduce(function(a,k){return a+mg[k].length},0)+'）';
 $('mv').innerHTML=ks.map(function(q){return '<div class="sg-mv"><span><b class="s'+q[0]+'">'+NM[q[0]]+'</b> → <b class="s'+q[1]+'">'+NM[q[1]]+'</b> <small>'+mg[q].length+'</small></span>'+chips(mg[q],'m'+q)+'</div>'}).join('')||'なし';
 $('cb').innerHTML=Object.keys(D.lists).concat(mine.length?['mine']:[]).map(function(k){var x=ok(k),a=cnt(x,0),b=cnt(x,2);return '<button type="button" class="sg-row'+(k===cur?' on':'')+'" data-l="'+k+'"><span class="g">'+esc(LN[k])+'<small>'+x.length+'</small></span>'+bar(a,20)+'<span class="m">上昇 '+sg(a[2]-b[2])+'<br>下落 '+sg(a[4]-b[4])+'</span></button>'}).join('')+'<p class="sg-sub">棒の数字は%。右は前週からの銘柄数の増減。押すとそのリストに切り替わります</p>';
 var by={};ix.forEach(function(i){var k=D.s[i];(by[k]=by[k]||[]).push(i)});var sk=Object.keys(by).filter(function(k){return by[k].length>=3&&D.sec[k]!=='その他'}).map(function(k){var a=cnt(by[k],0);return [k,a,a[2]/by[k].length]}).sort(function(a,b){return b[2]-a[2]||by[b[0]].length-by[a[0]].length});
 $('sec').hidden=!sk.length;$('t5').textContent=LN[cur]+'の分野ごとの内訳';$('sb').innerHTML=sk.map(function(x){return '<div class="sg-row"><span class="g">'+esc(D.sec[x[0]])+'<small>'+by[x[0]].length+'</small></span>'+bar(x[1],18)+'<span class="m">上昇 '+x[1][2]+'<br>下落 '+x[1][4]+'</span></div>'}).join('')+'<p class="sg-sub">上昇の割合が高い順。3銘柄以上の分野だけ。右は銘柄数</p>';
 curve(0);curve(2);mix()}
var W=null,sel=-1;
function load(){return W||(W=fetch('chart-data/stage-weekly.json?v='+D.session).then(function(r){if(!r.ok)throw 0;return r.json()}).catch(function(){W=null;return null}))}
function usd(x){return '$'+(+x).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})}
function pct(x){return (x>=0?'+':'−')+Math.abs(x).toFixed(1)+'%'}
function chart(J,hk){var v=$('pv'),c=J&&J.c[D.t[sel]];if(!c||J.session!==D.session){v.innerHTML='';$('pl').textContent='週足を読み込めませんでした。';return}
 var L=J.d.length-(when==='a'&&D.b?1:0),P=c.slice(0,L),A=P.map(function(_,i){if(i<29)return null;var a=0;for(var k=i-29;k<=i;k++){if(P[k]==null)return null;a+=P[k]}return a/30}),off=0;while(off<L&&P[off]==null)off++;
 var w=v.clientWidth,h=v.clientHeight,all=P.concat(A).filter(function(x){return x!=null}),lo=Math.min.apply(0,all),hi=Math.max.apply(0,all),R=w-52,o='',i;
 function X(k){return (k-off)/Math.max(1,L-1-off)*(R-6)+3}function Y(x){return h-26-(x-lo)/(hi-lo||1)*(h-44)}
 function S(k){if(k<33||A[k]==null||A[k-4]==null)return 0;var up=A[k]>=A[k-4],ab=P[k]>A[k];return ab&&up?2:ab?1:up?3:4}
 for(i=off;i<L-1;){var z=S(i+1),j=i;while(j<L-1&&S(j+1)===z)j++;if(z)o+='<rect x="'+X(i).toFixed(1)+'" y="0" width="'+(X(j)-X(i)).toFixed(1)+'" height="'+(h-20)+'" fill="'+C[z]+'" opacity=".13"/>';i=j}
 function line(a,col,sw){var d='',on=false;a.forEach(function(x,k){if(x==null){on=false;return}d+=(on?'L':'M')+X(k).toFixed(1)+' '+Y(x).toFixed(1);on=true});return '<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="'+sw+'" stroke-linejoin="round"/>'}
 o+=line(A,C[3],2.5)+line(P,INK,2);[lo,(lo+hi)/2,hi].forEach(function(x){o+='<text x="'+(R+6)+'" y="'+(Y(x)+4)+'" font-size="12" fill="'+MUT+'">'+(x>=1000?Math.round(x).toLocaleString():x.toFixed(x<100?1:0))+'</text>'});
 for(i=off+1;i<L;i++){var d=J.d[i];if(d.slice(0,7)!==J.d[i-1].slice(0,7)&&(+d.slice(5,7)-1)%6===0&&X(i)<R-30)o+='<text x="'+X(i)+'" y="'+(h-4)+'" font-size="12" fill="'+MUT+'">'+d.slice(0,4)+'/'+ +d.slice(5,7)+'</text>'}
 var q=hk==null?L-1:hk;if(P[q]!=null)o+=(hk==null?'':'<line x1="'+X(q)+'" x2="'+X(q)+'" y1="0" y2="'+(h-20)+'" stroke="'+MUT+'"/>')+'<circle cx="'+X(q)+'" cy="'+Y(P[q])+'" r="4.5" fill="'+INK+'" stroke="'+CARD+'" stroke-width="2"/>';v.innerHTML=o;
 $('pl').textContent=J.d[q].replace(/-/g,'/')+'の週　終値 '+(P[q]==null?'—':usd(P[q]))+'　30週線 '+(A[q]==null?'—':usd(A[q]));
 v.onpointermove=v.onpointerdown=function(e){var k=Math.round((e.clientX-v.getBoundingClientRect().left-3)/(R-6)*(L-1-off))+off;if(k>=off&&k<L&&k!==hk)chart(J,k)};v.onpointerleave=function(){chart(J)}}
function show(i){var r=rows()[i];if(!r)return;sel=i;var s=r[0],m=usd(r[5]),t=D.t[i];$('pt').textContent=t;$('ps').className='s'+s;$('ps').textContent=NM[s]+'・'+PH[ph(r)];
 $('pd').innerHTML=[['週終値',usd(r[6])],['30週線との差',pct(r[3])],['線の傾き（4週）',pct(r[4])],['このステージ',r[1]+'週目']].map(function(x){return '<div><dt>'+x[0]+'</dt><dd>'+x[1]+'</dd></div>'}).join('');
 $('pn').textContent={1:'30週線が上向きに変われば「上昇」、週終値が線（'+m+'）以下なら「下落」へ。',2:'週終値が30週線（'+m+'）以下になると「天井圏」へ。',3:'週終値が30週線（'+m+'）を上回れば「上昇」、線が下向きに変われば「下落」へ。',4:'週終値が30週線（'+m+'）を上回ると「底固め」へ。'}[s];
 $('pm').hidden=!det(t)||opened();$('pop').hidden=false;$('pv').innerHTML='';$('pl').textContent='週足を読み込み中…';$('px').focus();load().then(function(J){if(sel===i&&!$('pop').hidden)chart(J)})}
function hide(){$('pop').hidden=true;sel=-1}
// 銘柄を押したら、ほかのタブと同じ銘柄詳細を開く。30週線のチャートは詳細の中のボタンから。詳細がない銘柄（外国籍など）だけ直接こちらを出す
function det(t){return !!(window.DET&&window.DET[t]&&window.showDet)}
function opened(){var b=document.getElementById('dov-bg');return !!b&&b.classList.contains('open')}
window.stageWeek={has:function(t){return t in pos&&!!rows()[pos[t]]},show:function(t){if(t in pos)show(pos[t])}};
document.addEventListener('click',function(e){var x=e.target.closest?e.target.closest('#t-stage [data-i],#t-stage [data-l],#t-stage [data-w],#t-stage [data-o],.cfs-ov [data-i],.cfs-ov [data-l],.cfs-ov .sg-more'):null;if(e.target===$('pop'))return hide();if(!x)return;
 if(x.dataset.i!=null){var i=+x.dataset.i;return det(D.t[i])?window.showDet(D.t[i]):show(i)}if(x.dataset.o)open[x.dataset.o]=1;else if(x.dataset.l){cur=x.dataset.l;open={}}else{when=x.dataset.w;open={}}draw()});
$('go').onclick=function(){mine=parse($('in').value);try{localStorage.setItem('stage-map-mine',$('in').value)}catch(e){}draw()};
$('px').onclick=hide;$('pm').onclick=function(){var t=D.t[sel];hide();window.showDet(t)};document.addEventListener('keydown',function(e){if(e.key==='Escape')hide()});
document.body.appendChild($('pop'));
var wa=root.querySelector('[data-w=a]'),wb=root.querySelector('[data-w=b]');wa.textContent=md(D.week)+'の週（確定）';if(D.b)wb.textContent=md(D.run)+'時点（途中）';else wa.parentNode.hidden=true;
draw();if(window.ResizeObserver){var last=0,ro=new ResizeObserver(function(){var w=$('cv1').clientWidth;if(w!==last){last=w;curve(0);curve(2);mix()}});ro.observe($('cv1'))}
})();"""


STYLE = f"""<style id="{STYLE_ID}">
.s1{{--c:#3d6db8;--t:#3a5987;--b:#e6ebf2}}.s2{{--c:#17803f;--t:#126b34;--b:#e2eee4}}.s3{{--c:#c98a1b;--t:#855606;--b:#f6ecd6}}.s4{{--c:#b3362c;--t:#a12d24;--b:#f6e4e0}}
#t-stage [hidden],#sg-pop[hidden]{{display:none!important}}
.sg-ctl button,.sg-ph button,#sg-pm,#sg-go{{font:inherit;font-size:13.5px;font-weight:600;color:#1c1b19;background:#f7f6f2;border:1px solid #cfcbc0;border-radius:9px;min-height:40px;padding:0 13px;cursor:pointer;white-space:nowrap}}
.sg-ctl button[aria-pressed=true]{{background:#1c1b19!important;color:#fff!important;border-color:#1c1b19!important}}
.sg-tabs,.sg-when{{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}}
#sg-mine textarea{{display:block;width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:9px;border:1px solid #cfcbc0;border-radius:9px;background:#fff;color:#1c1b19;margin-bottom:6px}}#sg-mine p{{font-size:12px;color:#6b685e;margin:6px 0}}
#sg-lead{{font-size:14px;line-height:1.65;margin:4px 0 10px}}.sg-sub{{font-size:12px;line-height:1.55;color:#6b685e;margin:7px 0}}
.sg-bd{{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}}.sg-pair{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:auto auto 1fr;border-radius:12px;overflow:hidden}}
.sg-hd,.sg-ls{{background:var(--b);padding:10px}}.sg-hd{{border-top:5px solid var(--c);display:flex;justify-content:space-between;align-items:flex-end;color:var(--t);font-weight:800;font-size:16px;line-height:1.25}}.sg-hd small{{display:block;font-size:12px;font-weight:600}}.sg-hd b{{font-size:29px;line-height:1;font-variant-numeric:tabular-nums}}
.sg-cv{{grid-column:1/3}}.sg-cv.p1{{background:linear-gradient(90deg,#e6ebf2 50%,#e2eee4 50%)}}.sg-cv.p3{{background:linear-gradient(90deg,#f6ecd6 50%,#f6e4e0 50%)}}.sg-cv svg{{display:block;width:100%;height:290px}}
.sg-ls h3{{font-size:13px;margin:0 0 7px;color:var(--t)}}.sg-ls h3 span{{font-weight:500;color:#6b685e;margin-left:6px}}.sg-ls>div+div{{border-top:1px solid #cfcbc0;margin-top:12px;padding-top:9px}}
.sg-chips{{display:flex;flex-wrap:wrap;gap:6px}}.sg-tk,.sg-more{{position:relative;white-space:nowrap;letter-spacing:-.02em;font:inherit;font-size:11px;font-weight:700;line-height:1;width:calc((100% - 12px)/3);max-width:58px;min-height:30px;padding:0;border-radius:7px;background:#f7f6f2;color:#1c1b19;border:1px solid var(--c);cursor:pointer}}
.sg-more{{width:auto;padding:0 6px;border:0;background:none;color:#46443d;text-decoration:underline}}.sg-tk.new{{border-width:2px}}.sg-ls .sg-tk.new::after{{content:"";position:absolute;right:-4px;top:-4px;width:8px;height:8px;border-radius:50%;background:#2659ab;border:1.5px solid #f7f6f2}}
.sg-mv{{border-top:1px solid #dedbd2;padding:8px 0}}.sg-mv>span{{display:block;font-size:13px;margin-bottom:6px}}.sg-mv b{{color:var(--t)}}.sg-mv small{{color:#6b685e;margin-left:4px}}.sg-mv .sg-tk{{width:58px}}
.sg-row{{display:grid;grid-template-columns:minmax(0,7.6em) minmax(0,1fr) 5em;gap:8px;align-items:center;width:100%;font:inherit;font-size:12.5px;text-align:left;color:#1c1b19;background:none;border:0;border-top:1px solid #dedbd2;padding:8px 4px;font-variant-numeric:tabular-nums}}button.sg-row{{cursor:pointer}}.sg-row.on{{background:#e9e6de}}.sg-row .g{{line-height:1.35;font-weight:600}}.sg-row .g small{{color:#6b685e;font-weight:400;margin-left:5px}}.sg-row .m{{font-size:11.5px;line-height:1.4;text-align:right;color:#46443d}}
.sg-bar{{display:flex;gap:2px;border-radius:4px;overflow:hidden}}.sg-bar i{{display:flex;align-items:center;justify-content:center;font-style:normal;font-size:11px;font-weight:700;color:#fff}}
.sg-key{{display:flex;flex-wrap:wrap;gap:3px 13px;font-size:12px;margin-top:6px}}.sg-key i{{display:inline-block;width:10px;height:10px;border-radius:2px;background:var(--c);margin-right:5px}}#sg-mix{{display:block;width:100%;height:210px;touch-action:pan-y}}
#sg-study p{{font-size:13px;line-height:1.6;margin:4px 0}}#sg-study table{{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}}#sg-study th,#sg-study td{{text-align:right;padding:7px 3px;border-bottom:1px solid #dedbd2}}#sg-study th{{font-size:11.5px;color:#6b685e}}#sg-study th:first-child,#sg-study td:first-child{{text-align:left}}#sg-study td:first-child{{font-weight:700;color:var(--t)}}
.sg-note{{font-size:12px;line-height:1.65;color:#46443d;margin-top:8px}}.sg-note summary{{cursor:pointer;color:#6b685e;font-weight:700}}
#sg-pop{{position:fixed;inset:0;z-index:99995;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;padding:10px}}.sg-box{{background:#f7f6f2;color:#1c1b19;border-radius:15px;padding:15px;width:min(640px,100%);max-height:92vh;overflow:auto;box-sizing:border-box}}
.sg-ph{{display:flex;align-items:center;gap:9px}}.sg-ph b{{font-size:24px}}.sg-ph span{{color:var(--t);background:var(--b);border-radius:7px;padding:4px 9px;font-weight:700;font-size:13px}}.sg-ph button{{margin-left:auto}}#sg-pd{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:11px 0}}#sg-pd dt{{font-size:12px;color:#6b685e}}#sg-pd dd{{margin:0;font-size:18px;font-weight:700;font-variant-numeric:tabular-nums}}#sg-pv{{display:block;width:100%;height:240px;touch-action:pan-y}}#sg-pn{{font-size:14px;line-height:1.6;margin:6px 0 11px}}
@media(min-width:900px){{#t-stage .sg-bd{{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0;border-radius:12px;overflow:hidden}}#t-stage .sg-pair{{border-radius:0}}#sg-pd{{grid-template-columns:repeat(4,1fr)}}.sg-row{{grid-template-columns:15em minmax(0,1fr) 6em}}.sg-tk{{font-size:12.5px;letter-spacing:0}}}}
</style>"""
STATE_RE = re.compile(rf'<script id="{STATE_ID}" type="application/json">(.*?)</script>', re.S)
STYLE_RE = re.compile(rf'<style id="{STYLE_ID}">.*?</style>', re.S)


def embedded_state(text: str) -> dict | None:
    m = STATE_RE.search(text)
    try:
        return json.loads(m.group(1).replace("<\\/", "</")) if m else None
    except ValueError:
        return None


def _seed(root: Path) -> dict:
    try:
        return json.loads((root / SEED).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _strip(text: str, a: str, b: str) -> str:
    return re.sub(re.escape(a) + r".*?" + re.escape(b), "", text, flags=re.S)


def apply(text: str, root: Path, state: dict | None = None) -> str:
    st = state or embedded_state(text)
    seed = _seed(root)
    if state is None and seed and (not st or seed.get("session", "") >= st.get("session", "")):
        st = seed
    if not st or not st.get("a"):
        return text
    footer = next((x for x in ("<footer class='disc'>", '<footer class="disc">') if x in text), None)
    if footer is None or "</nav>" not in text:
        print("stage map: page anchors not found; tab not inserted", flush=True)
        return text
    raw = json.dumps(st, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = STYLE_RE.sub("", _strip(_strip(text, NAV_START, NAV_END), SEC_START, SEC_END))
    body = section_html(st).replace(f'<section id="{TAB_ID}" data-noxfold="1">', f'<section id="{TAB_ID}" data-noxfold="1"><script id="{STATE_ID}" type="application/json">{raw}</script>', 1)
    nav = f'{NAV_START}<a class="tabx" href="#{TAB_ID}" onclick="tab(\'{TAB_ID}\',this);return false;">ステージ</a>{NAV_END}'
    m = (re.search(r"<!-- BLUE_MAP_NAV_END -->", out) or re.search(r'<a class="tabx"[^>]*href="#t-themes"[^>]*>.*?</a>', out, re.S))
    at = m.end() if m else out.find("</nav>")
    out = out[:at] + nav + out[at:]
    out = out.replace(footer, body + footer, 1)
    return out.replace("</head>", STYLE + "</head>", 1)


def rerender(text: str, root: Path) -> str:
    return apply(text, root)


def run(text: str, frame: pd.DataFrame, root: Path, session: str) -> str:
    from rule_refresh import page_det
    stored = _seed(root).get("members") or {}
    lists = {**stored, **fetch_members()}
    have = set(frame["ticker"].unique())
    for k in INDEXES:                  # BRK.B / BRK-B: the frame's own spelling, Yahoo's for the rest
        lists[k] = [t if t in have else t.replace(".", "-") for t in lists.get(k, [])]
    extra = [t for k in INDEXES for t in lists.get(k, []) if t not in have]
    try:
        more = fetch_extra(sorted(set(extra)), session)
        if more is not None:
            frame = pd.concat([frame[["ticker", "date", "close", "volume"]], more], ignore_index=True)
    except Exception as exc:
        print(f"stage map: members outside the universe skipped: {exc!r}", flush=True)
    try:
        import blue_map
        b = blue_map.embedded_state(text) or {}
        if b.get("session") == session:
            lists["blue"] = [r["t"] for r in b["stocks"]]
    except Exception as exc:
        print(f"stage map: 青 list skipped: {exc!r}", flush=True)
    lists["watch"] = watch_names(text)
    det = page_det(text)
    sectors = {t: re.sub(r"^\d+\.\s*", "", str(d.get("sec") or "")).strip() or "その他" for t, d in det.items()}
    res = compute(frame, session, lists, sectors)
    if res is None:
        print("stage map: not enough history for the session; keeping the stored tab", flush=True)
        return apply(text, root)
    st, weekly = res
    for path, obj in ((SEED, st), (WEEKLY, weekly)):
        try:
            (root / path).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        except OSError as exc:
            print(f"stage map: {path} not written: {exc!r}", flush=True)
    print("stage map: " + ", ".join(f"{k} {len(v)}" for k, v in st["lists"].items()), flush=True)
    return apply(text, root, st)
