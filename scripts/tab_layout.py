"""One place that decides which card sits on which tab (display only, 2026-12-31).

The modules were added one by one, each next to a neighbour, so one subject ended up on several tabs (RS lines on RS and
Setups, macro on Daily and Weekly, leaders on four tabs ...).  This runs last (render_jev_ranking.render, after tab_order
and before the page hash) and only moves finished cards: no number, wording of a rule, or card content changes.

* LAYOUT  the tabs that are laid out again: sections with the cards they hold, taken from any tab
* NEW     a tab the modules do not know (先導株); its section and link are made here
* APPEND  cards added at the end of a tab that otherwise stays as it is
* GROUPS  tabs shown together under one name (their sections, scripts and styles stay as they are)

Every module still expects its card at the old place.  So each moved piece leaves a marker, and restore() puts the page
back byte for byte: the display-only workflow, render() and the Jev candidate list call it first.
A card that is not listed stays on its tab, at the end.  If anything does not add up the page is left as it was.
"""
from __future__ import annotations

import base64
import html
import re
from html.parser import HTMLParser

STYLE_ID, SCRIPT_ID = "tab-layout-style", "tab-layout-script"
NUMS = "①②③④⑤⑥⑦⑧⑨⑩"
DROP = "drop"            # shown elsewhere already

# (tab it comes from, "#id" or the start of its heading)
M, W, T, S, N, R, A = "t-market", "t-weekly", "t-themes", "t-today", "t-narr", "t-rotation", "t-alloc"
LAYOUT = {
    "t-market": [
        ("結論と行動", "Verdict & Action", "今日・1週間・1カ月・ローテを一画面",
         [(M, ".banner"), (M, "今日のマーケット"), (M, "#phase-check"), (M, "#decline-anatomy"), (M, "#rule-changelog")]),
        ("相場の強さ", "Market Strength", "上げているのは一部か、全体か",
         [(M, "マーケットパルス推移"), (M, "#mc57-component-fold"), (M, "マーケット・パフォーマンス"), (M, "指数・ボラティリティ 長期推移"),
          (M, "#daily-index-internals-divergence"), (W, "広域ブレッドス"), (M, "ブレッドス推移（200日線上の割合）"), (M, "ブレッドス推移（50日線上の割合）"),
          (M, "52週 新高値"), (M, "騰落ライン"), (M, "売買代金 参加度"), (M, "集積／分散")]),
        ("崩れの兆し", "Warning Signs", "点灯が増えるほど守りを固める",
         [(M, "レジーム警戒灯"), (M, "ディストリビューション・デイ"), (M, "VIX期間構造"), (M, "オプション想定変動幅"), (M, "センチメント")]),
        ("反転の確認", "Reversal", "下げが終わったかを見る", [(M, "フォロースルー・デイ"), (M, "VIX反転シーケンス")]),
    ],
    "t-alloc": [("", "", "", [(A, "#mc57-swing-screener"), (A, "#mc57-pickup-watch"), (A, "#sector-heat"), (A, "#high-zone")])],
    "t-rotation": [
        ("どこに資金が向かっているか", "Where the Money Is", "RRG（相対力と勢い）で、どのセクターへ動いているか",
         [(R, "資金フロー"), (R, "key:gics11"), (N, "#nv-sec-us"), (M, "攻守ローテーション")]),
        ("何が指数を支えているか", "Market Leadership", "サイズ別・時価総額加重と等ウェイトの差",
         [(R, "#market-leadership-summary"), (R, "key:leadership"), (R, "key:concentration"), (R, "key:relative")]),
        ("その資金は広いか、数銘柄か", "Index vs Breadth", "指数だけ強い業種に注意", [(R, "指数と中身の乖離")]),
        ("セクター・業種ETFの一覧", "Sector ETFs", "日・週・月の騰落率", [(R, "セクター温度マップ"), (R, "セクターETF強弱")]),
    ],
    "t-themes": [
        ("今のテーマ", "Theme Gate", "着火・広がり・過熱でないの3条件", [(T, "#mc57-theme-gate"), (T, "#cross-themes")]),
        ("主導している業種", "Leading Groups", "ETFではなく構成銘柄の実データで見る", [(T, "主導セクター・業種")]),
        ("一覧と参考", "All Sub-Themes", "全サブテーマのRSと、テーマETFの位置", [(T, "fold:サブテーマ別RS"), (T, "テーマETFの温度計")]),
    ],
    "t-lead": [
        ("個別株に追い風か", "Stock Environment", "ブレイクは報われているか、先導株は多いか",
         [(M, "#mc57-breakout-health"), (M, "リーダーの強さ")]),
        ("先導株", "Leaders", "今、相場を引っ張っている銘柄",
         [(T, "#mc57-trend-leaders"), (T, "強い業種の主導株"), (M, "先導株モメンタム・ラン"), (M, "転換初動リーダーボード")]),
    ],
    "t-rs": [
        ("RS線", "@rs-lines", "", [("t-rs", "#rs-lines"), (S, "#rsline-lead")]),        # brings its own header
        ("RSの順位", "RS Ranking", "3・6・9か月の上昇率の順位",
         [("t-rs", "RSマルチタイムフレーム比較"), ("t-rs", "Top10 IN"), ("t-rs", "RS189 継続性"), ("t-rs", ".rsx-grid")]),
    ],
    "t-find": [
        ("1銘柄を調べる", "One Ticker", "気になる銘柄の詳細と、条件を満たすか", [(S, "銘柄検索"), ("t-find", "#finder-check")]),
        ("条件で探す", "Finder", "検証済みの型と、自分の条件", [("t-find", "#finder"), ("t-find", "何が効いて")]),
    ],
    "t-today": [
        ("", "", "", [(S, "#setups-intro")]),
        ("IPOベース（上場2年以内）", "IPO Base", "上場後の最初のベース", [(S, "#ipo-base-watch")]),
        ("大化け候補", "Re-Leader Breakouts", "深い押しから高値を取り返す元主役", [(S, "#bagger-watch")]),
        ("オプション配置（検証中）", "Option Layout", "参考表示", [(S, "#option-layout")]),
    ],
    "t-narr": [
        ("今日の相場", "Market by Horizon", "時間軸ごとに何が主役か", [(N, "#nv-hz-us")]),
        ("物語", "Narrative Ledger", "物語ごとのステージ", [(N, "#nv-stage-us"), (N, "#nv-pairs")]),
        ("個別株", "Positions × Narrative", "Positionsの銘柄はどの物語にいるか", [(N, "#nv-stocks")]),
        ("記録", "Stage Log", "あとから書き換えない", [(N, "#nv-log")]),
    ],
    "t-weekly": [
        ("", "", "", [(W, "今週の結論")]),
        ("来週の予定", "Week Ahead", "FOMC・雇用統計・CPIなどの日程", [(W, "来週の経済指標")]),
        ("今週の動き", "This Week", "1週間でどこが変わったか", [(W, "今週の変化"), (W, "週次騰落ボード")]),
        ("マクロ", "Macro", "信用・流動性・金利・景気",
         [(M, "信用と金利"), (M, "ネット流動性"), (M, "クレジット推移"), (W, "マクロ圧力"), (W, "金利レジーム"), (W, "構造マクロ")]),
        ("データの状態", "Data Quality", "欠けがあれば数字を割り引いて読む", [(W, "データ品質")]),
    ],
}
APPEND = {
    "t-record": [("予測の答え合わせ", "Prediction Log", "サイトに出した確率は当たっているか", [(M, "#prediction-log")])],
    "t-post1": [("青の地図", "Trend Map", "上昇トレンドの銘柄数とテーマ", [("t-blue", ".postwrap"), ("t-blue", "details:X用の下書き"), ("t-blue", "details:note用の下書き"),
                                                              ("t-blue", ".bm-sub")])],
    "t-port": [("口座の記録（使っていない）", "Equity Log", "残高は公開ページに置かないため、別に記録する",
                [(A, "エクイティ記録"), (A, "エクイティカーブ"), (W, "自分 vs QQQ円建て")])],
}
DROPPED = [(M, "key:leadership")]                     # the same chart is on Rotation
# tabs that exist only in the layout -> (name, the tab they stand in front of)
NEW = {"t-lead": ("先導株", "t-rs")}
# tab whose name stays -> (label, parts shown together in this order: section, part name)
GROUPS = [
    ("t-today", "銘柄を探す", (("t-find", "検索"), ("t-today", "Setups"), ("t-movers", "値動き"))),
    ("t-narr", "物語・ニュース", (("t-narr", "物語"), ("t-jev", "ニュース期待値"))),
]
LABELS = {"t-weekly": "マクロ・週次"}
# card moved away from a tab whose styles start with the tab's id
SCOPES = [("t-narr", "#nv-sec-us"), ("t-blue", "#t-post1")]
# sentences that name a place (exact text -> new text)
TEXTS = [
    ("①で来週のイベント、②で今週の地合いと騰落、③でブレッドスとデータ品質、④で口座の結果を確認。この4点で来週の基本姿勢（攻め/維持/守り）を決める。",
     "来週の予定 → 今週の動き → マクロの順に見て、来週の基本姿勢（攻め/維持/守り）を決める。"),
    ("クレジット（OAS）と実質金利。全量はWeekly。", "クレジット（OAS）と実質金利の要点。全体は下のマクロ圧力と金利レジーム。"),
    ("（200日線上の比率はDailyのブレッドス推移を参照）", "（200日線上の比率は下のブレッドス推移を参照）"),
    ("テーマ判定→客観スクリーン→主導業種→その中の主導株の順。", "テーマ判定→主導業種→全サブテーマの順。先導株の銘柄は <b>先導株</b> タブ。"),
    ("<span>ブレイク成功度（Daily）</span>", "<span>ブレイク成功度（上のカード）</span>"),
    ("詳しくはDailyタブ", "詳しくは先導株タブ"),
    ("対象はPositionsタブとSetupsタブに載っている銘柄だけです", "対象はPositionsタブと、「銘柄を探す」タブのSetupsに載っている銘柄だけです"),
]

CSS = (
    'body.tl section{display:none!important}body.tl section.on{display:block!important}'
    'nav a.tl-hid{display:none!important}'
    '.tl-jump{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin:2px 0 6px;padding:2px 0}.tl-jump::-webkit-scrollbar{display:none}'
    '.tl-jump button.tl-j{flex:0 0 auto;font-size:12px!important;font-weight:700;color:#46443d;background:#f6f5f1;border:1px solid #dedbd2;border-radius:14px;padding:6px 11px;cursor:pointer}'
    '.tl-part{font-size:17px;font-weight:800;color:#1c1b19;margin:22px 0 2px;padding-top:14px;border-top:2px solid #1c1b19;scroll-margin-top:60px}'
    '.tl-part.first{margin-top:8px;padding-top:0;border-top:0}'
    'section>.msec[id^="tl-"]{scroll-margin-top:60px}'
    'details.tl-fold{margin:8px 0}details.tl-fold>summary{cursor:pointer;font-size:13px;font-weight:700;color:#2659ab;padding:10px 12px;background:#f6f5f1;border:1px solid #dedbd2;border-radius:10px}'
)
JS = r"""(function(){
var G=__GROUPS__,L={};Object.keys(G).forEach(function(k){G[k].forEach(function(m){L[m]=k})});
document.body.classList.add('tl');
var o=window.tab;
window.tab=function(id,btn){var k=L[id]||id,b=k===id?btn:document.querySelector('nav a.tabx[href="#'+k+'"]');
o(k,b||btn);(G[k]||[]).forEach(function(m){var s=document.getElementById(m);if(s)s.classList.add('on')});
if(id==='t-port'){try{eqInit()}catch(e){}}
if(k!==id)go(id)};
function go(x){var e=document.getElementById(x);if(!e)return;var h=e.tagName==='SECTION'?(e.querySelector('.tl-part')||e):e;
window.scrollTo(0,h.getBoundingClientRect().top+window.scrollY-60)}
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.tl-jump button');if(b)go(b.dataset.tl)});
var cur=(location.hash||'').slice(1);
if(document.readyState!=='loading'&&/^t-/.test(cur)&&document.getElementById(cur))goTab(cur);
})();"""


class LayoutError(ValueError):
    pass


# ----------------------------------------------------------------------------- reading the page
class _Children(HTMLParser):
    """(start, end, tag, attrs) of the direct children of a fragment."""
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self, text: str):
        super().__init__(convert_charrefs=False)
        self.lines = [0]
        for m in re.finditer("\n", text):
            self.lines.append(m.end())
        self.text, self.stack, self.out, self.open = text, [], [], None
        self.feed(text)
        self.close()
        if self.stack:
            raise LayoutError(f"unclosed <{self.stack[-1]}>")

    def _pos(self) -> int:
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            if not self.stack:
                self.out.append((self._pos(), self._pos() + len(self.get_starttag_text()), tag, dict(attrs)))
            return
        if not self.stack:
            self.open = (self._pos(), tag, dict(attrs))
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        if not self.stack:
            self.out.append((self._pos(), self._pos() + len(self.get_starttag_text()), tag, dict(attrs)))

    def handle_endtag(self, tag):
        if tag not in self.stack:
            if tag in ("p", "br"):
                return
            raise LayoutError(f"stray </{tag}>")
        while self.stack.pop() != tag:       # an unclosed li / p / option inside
            pass
        if not self.stack:
            end = self.text.index(">", self._pos()) + 1
            self.out.append((self.open[0], end, self.open[1], self.open[2]))


def _section(text: str, tab: str) -> tuple[int, int] | None:
    """Span of the inside of <section id=tab>."""
    m = re.search(rf"<section\b[^>]*\bid=['\"]{re.escape(tab)}['\"][^>]*>", text)
    if not m:
        return None
    end = text.find("</section>", m.end())
    return (m.end(), end) if end > 0 else None


def _plain(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def _heading(fragment: str) -> str:
    m = re.search(r"<h2\b[^>]*>(.*?)</h2>", fragment, re.S) or re.search(r"<summary\b[^>]*>(.*?)</summary>", fragment, re.S)
    return _plain(m.group(1)) if m else ""


def _is(sel: str, tag: str, attrs: dict, raw: str) -> bool:
    cls = (attrs.get("class") or "").split()
    if sel.startswith("fold:"):
        sel = sel[5:]
    if sel.startswith("#"):
        return attrs.get("id") == sel[1:] or (sel == "#mc57-component-fold" and f'id="{sel[1:]}"' in raw)
    if sel.startswith("key:"):
        return attrs.get("data-history-key") == sel[4:]
    if sel.startswith("details:"):
        m = re.match(r"<details\b[^>]*><summary\b[^>]*>(.*?)</summary>", raw, re.S)
        return tag == "details" and bool(m) and _plain(m.group(1)).startswith(sel[8:])
    if sel.startswith("."):
        return sel[1:] in cls
    return "card" in cls and _heading(raw).startswith(sel)


# ----------------------------------------------------------------------------- markers
def _b64(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def _keep(s: str) -> str:
    """A comment that remembers a piece that is no longer shown."""
    return f"<!--tl:k {_b64(s)}-->"


GEN = re.compile(r"<!--tl:n-->.*?<!--/tl:n-->", re.S)
SWAP = re.compile(r"<!--tl:t ([\w+/=]+)-->.*?<!--/tl:t-->", re.S)
KEEP = re.compile(r"<!--tl:k ([\w+/=]*)-->")
MOVED = re.compile(r"<!--tl:b (\d+)-->(.*?)<!--/tl:b \1-->", re.S)


def restore(text: str) -> str:
    """The page as the modules left it (no-op on a page without a layout)."""
    if "<!--tl:" not in text:
        return text
    for tab, sel in SCOPES:
        text = text.replace(f":is(#{tab},{sel})", f"#{tab}")
    pieces: dict[str, str] = {}

    def take(m):
        pieces[m.group(1)] = m.group(2)
        return ""
    # sections first (their number is 9000+), then the cards inside
    for _ in range(2):
        text = MOVED.sub(take, text)
        text = re.sub(r"<!--tl:h (\d+)-->", lambda m: pieces.pop(m.group(1), m.group(0)), text)
    text = GEN.sub("", text)
    text = SWAP.sub(lambda m: base64.b64decode(m.group(1)).decode("utf-8"), text)
    return KEEP.sub(lambda m: base64.b64decode(m.group(1)).decode("utf-8"), text)


# ----------------------------------------------------------------------------- building
def _header(n: int, title: str, en: str, sub: str, hid: str) -> str:
    e = html.escape
    return (f'<div class="msec" id="{hid}"><div class="msec-l">{NUMS[n]} {e(title)}<span class="msec-en">{e(en)}</span></div>'
            f'<div class="msec-q">{e(sub)}</div></div>')


def _jump(items: list[tuple[str, str]]) -> str:
    if len(items) < 2:
        return ""
    return '<div class="tl-jump">' + "".join(
        f'<button type="button" class="tl-j" data-tl="{i}">{html.escape(t)}</button>' for i, t in items) + "</div>"


def _new(s: str) -> str:
    return f"<!--tl:n-->{s}<!--/tl:n-->"


def _apply(text: str) -> str:
    tabs = {t for t in [*LAYOUT, *APPEND, *(c[0] for spec in (*LAYOUT.values(), *APPEND.values()) for s in spec for c in s[3])]}
    inner, kids = {}, {}
    for t in tabs:
        span = _section(text, t)
        if span:
            inner[t] = text[span[0]:span[1]]
            kids[t] = [(a, b, tag, at, inner[t][a:b]) for a, b, tag, at in _Children(inner[t]).out]
    grouped = {p for _, _, parts in GROUPS for p, _ in parts}
    pieces: dict[int, str] = {}
    marks: dict[str, list[tuple[int, int, str]]] = {t: [] for t in inner}
    taken: set[tuple[str, int]] = set()

    def grab(tab: str, sel: str) -> str:
        """The card in its new place; its old place gets a marker.  Missing cards are skipped (an optional module)."""
        hits = [k for k in kids.get(tab, []) if _is(sel, k[2], k[3], k[4])]
        if len(hits) > 1:
            raise LayoutError(f"{tab} {sel}: {len(hits)} matches")
        if not hits:
            print(f"tab layout: {tab} {sel} not on the page", flush=True)
            return ""
        a, b, _, _, raw = hits[0]
        if (tab, a) in taken:
            raise LayoutError(f"{tab} {sel}: used twice")
        taken.add((tab, a))
        n = len(pieces) + 1
        pieces[n] = raw
        marks[tab].append((a, b, f"<!--tl:h {n}-->"))
        out = f"<!--tl:b {n}-->{raw}<!--/tl:b {n}-->"
        if sel.startswith("fold:"):
            out = (_new(f'<details class="tl-fold"><summary>{html.escape(_heading(raw))}を開く</summary>') + out + _new("</details>"))
        return out

    def build(tab: str, spec: list, start: int = 0) -> tuple[str, list[tuple[str, str]]]:
        body, heads, n = "", [], start
        for title, en, sub, cards in spec:
            got = "".join(grab(t, s) for t, s in cards)
            if not got:
                continue
            if title:
                hid = en[1:] if en.startswith("@") else f"tl-{tab[2:]}-{n + 1}"
                if not en.startswith("@"):
                    body += _new(_header(n, title, en, sub, hid))
                heads.append((hid, title))
                n += 1
            body += got
        return body, heads

    for tab, sel in DROPPED:
        hit = [k for k in kids.get(tab, []) if _is(sel, k[2], k[3], k[4])]
        twin = [k for k in kids.get(R, []) if _is(sel, k[2], k[3], k[4])]
        if hit and twin:
            marks[tab].append((hit[0][0], hit[0][1], _keep(hit[0][4])))
            taken.add((tab, hit[0][0]))
    tops, ends = {}, {}
    new_tabs = [t for t, (_, before) in NEW.items() if before in inner]
    for tab, spec in LAYOUT.items():
        if tab in inner or tab in new_tabs:
            ends[tab], heads = build(tab, spec)
            tops[tab] = _jump(heads) if tab not in grouped else ""
    for tab, spec in APPEND.items():
        if tab in inner:
            ends[tab] = build(tab, [("", *s[1:]) for s in spec])[0]
            title, en, sub, _ = spec[0]
            if ends[tab]:
                ends[tab] = _new(f'<div class="msec"><div class="msec-l">{html.escape(title)}<span class="msec-en">{html.escape(en)}</span></div>'
                                 f'<div class="msec-q">{html.escape(sub)}</div></div>') + ends[tab]
    for tab in LAYOUT:                     # old headers go, cards nobody listed follow at the end
        for a, b, _, at, raw in kids.get(tab, []):
            cls = (at.get("class") or "").split()
            if (tab, a) in taken:
                continue
            if "msec" in cls:
                marks[tab].append((a, b, _keep(raw)))
            elif "card" in cls:
                print(f"tab layout: {tab} 「{_heading(raw)[:30]}」 is not listed; kept at the end", flush=True)
                n = len(pieces) + 1
                pieces[n] = raw
                marks[tab].append((a, b, f"<!--tl:h {n}-->"))
                ends[tab] += f"<!--tl:b {n}-->{raw}<!--/tl:b {n}-->"
    for a, b, _, at, raw in kids.get("t-blue", []):      # its 投稿用 header, once the pieces are on Publish
        if "msec" in (at.get("class") or "") and "投稿用" in raw and any(t == "t-blue" for t, _ in taken):
            marks["t-blue"].append((a, b, _keep(raw)))

    # group parts: a name for each, and one row of buttons on the first
    parts = [(lead, label, [(p, nm) for p, nm in ps if _section(text, p)]) for lead, label, ps in GROUPS]
    for lead, _, ps in parts:
        for i, (p, nm) in enumerate(ps):
            head = f'<div class="tl-part{"" if i else " first"}">{html.escape(nm)}</div>'
            tops[p] = (_jump(ps) if i == 0 else "") + head + tops.get(p, "")
    for tab in {*inner, *(p for _, _, ps in parts for p, _ in ps)}:
        span = _section(text, tab)
        body = text[span[0]:span[1]]
        # the cards go before the tab's own scripts, which look them up as they run
        at = min([a for a, _, tag, _, _ in kids.get(tab, []) if tag == "script"], default=len(body))
        edits = [*marks.get(tab, []), (at, at, ends.get(tab, ""))]
        for a, b, mark in sorted(edits, key=lambda x: (x[0], x[1]), reverse=True):
            body = body[:a] + mark + body[b:]
        body = (_new(tops[tab]) if tops.get(tab) else "") + body
        text = text[:span[0]] + body + text[span[1]:]
    for tab in new_tabs:
        at = re.search(rf"<section\b[^>]*\bid=['\"]{NEW[tab][1]}['\"]", text).start()
        text = text[:at] + _new(f'<section id="{tab}">') + _new(tops[tab]) + ends[tab] + _new("</section>") + text[at:]
    # sections of a group next to each other, in the group's order
    number = 9000
    for lead, _, ps in parts:
        block, first = "", None
        for p, _ in ps:
            m = re.search(rf"<section\b[^>]*\bid=['\"]{p}['\"][^>]*>.*?</section>", text, re.S)
            number += 1
            block += f"<!--tl:b {number}-->{m.group(0)}<!--/tl:b {number}-->"
            text = text[:m.start()] + f"<!--tl:h {number}-->" + text[m.end():]
            first = first or f"<!--tl:h {number}-->"
        if first:
            text = text.replace(first, first + block, 1)
    text = _navigation(text, parts, new_tabs)
    for old, new in TEXTS:
        text = _swap(text, old, new)
    for tab, sel in SCOPES:
        text = re.sub(r"(<style\b[^>]*>)(.*?)(</style>)",
                      lambda m: m.group(1) + re.sub(rf"#{tab}(?![\w-])(?=[ .>])", f":is(#{tab},{sel})", m.group(2)) + m.group(3), text, flags=re.S)
    groups = {lead: [p for p, _ in ps if p != lead] for lead, _, ps in parts if any(p == lead for p, _ in ps)}
    import json
    js = JS.replace("__GROUPS__", json.dumps(groups))
    text = text.replace("</head>", _new(f'<style id="{STYLE_ID}">{CSS}</style>') + "</head>", 1)
    i = text.rfind("</body>")
    return text[:i] + _new(f'<script id="{SCRIPT_ID}">{js}</script>') + text[i:]


def _swap(text: str, old: str, new: str) -> str:
    """Replace a sentence where it is page text (never inside a tag, a script or a style)."""
    at, out = 0, []
    for m in re.finditer(re.escape(old), text):
        i = m.start()
        code = any(text.rfind(f"<{t}", 0, i) > text.rfind(f"</{t}>", 0, i) for t in ("script", "style", "textarea"))
        if code or text.rfind("<", 0, i) > text.rfind(">", 0, i):
            continue
        out += [text[at:i], f"<!--tl:t {_b64(old)}-->{new}<!--/tl:t-->"]
        at = m.end()
    return "".join(out) + text[at:]


def _navigation(text: str, parts: list, new_tabs: list) -> str:
    m = re.search(r"<nav>(.*?)</nav>", text, re.S)
    if not m:
        raise LayoutError("no navigation")
    new = m.group(1)
    names = dict(LABELS) | {lead: label for lead, label, ps in parts if any(p == lead for p, _ in ps)}
    hidden = {p for lead, _, ps in parts if any(q == lead for q, _ in ps) for p, _ in ps if p != lead}

    def link(x):
        tab = x.group(2)
        if tab in names:
            return x.group(1) + names[tab] + x.group(4)
        if tab in hidden:
            return re.sub(r'class="tabx', 'class="tabx tl-hid', x.group(1), count=1) + x.group(3) + x.group(4)
        return x.group(0)
    new = re.sub(r'(<a\b[^>]*\bhref="#(t-[\w-]+)"[^>]*>)(.*?)(</a>)', link, new, flags=re.S)
    for tab in new_tabs:
        name, before = NEW[tab]
        a = re.search(rf'<a\b[^>]*\bhref="#{before}"', new)
        if not a:
            raise LayoutError(f"no link to {before}")
        new = (new[:a.start()] + f'<a class="tabx" href="#{tab}" onclick="tab(\'{tab}\',this);return false;">{name}</a>' + new[a.start():])
    return text[:m.start(1)] + _keep(m.group(1)) + _new(new) + text[m.end(1):]


def apply(text: str) -> str:
    """Lay the page out; on any doubt return it as the modules left it."""
    plain = restore(text)
    if not _section(plain, "t-market") or "</body>" not in plain:
        return plain
    try:
        out = _apply(plain)
        if restore(out) != plain:
            raise LayoutError("the page would not come back unchanged")
    except (LayoutError, AttributeError, ValueError) as exc:
        print(f"::warning title=Tab layout::left as it was: {exc}", flush=True)
        return plain
    return out
