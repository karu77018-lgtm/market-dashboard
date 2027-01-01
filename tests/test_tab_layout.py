"""The page is laid out by subject, and comes back byte for byte for the modules that built it."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tab_layout as tl  # noqa: E402

c = lambda title, extra="", body="": f'<div class="card"{extra}><div class="chd"><h2>{title}<span class="h2en">x</span></h2></div>{body}</div>'  # noqa: E731
nav = lambda *t: "<nav>" + "".join(f'<a class="tabx" href="#{x}" onclick="tab(\'{x}\',this);return false;">{x}</a>' for x in t) + "</nav>"  # noqa: E731
TABS = ("t-market", "t-rotation", "t-themes", "t-rs", "t-today", "t-movers", "t-blue", "t-stage", "t-find", "t-narr", "t-jev", "t-weekly", "t-post1")
PAGE = ('<html><head><style>#t-narr .nv-a{x:1}#t-narr-x{y:1}</style></head><body>' + nav(*TABS)
        + '<section class="on" id="t-market"><div class="msec"><div class="msec-l">① old</div></div>\n'
        + c("今日のマーケット") + c("信用と金利 Credit", body='<div class="sub">クレジット（OAS）と実質金利。全量はWeekly。</div>') + c("サイズ別", ' data-history-key="leadership"') + c("新しいカード")
        + '</section><section id="t-rotation">' + c("サイズ別", ' data-history-key="leadership"')
        + '</section><section id="t-themes">' + c("トレンド先導株", ' id="mc57-trend-leaders"') + c("サブテーマ別RS")
        + '</section><section id="t-rs">' + c("Top10 IN / OUT履歴") + '</section><section id="t-movers">m</section>'
        + '<section id="t-today">' + c("銘柄検索", body="<br/><input id='q'><p>a<p>b") + c("RSライン先行", ' id="rsline-lead"')
        + '</section><section id="t-weekly">' + c("金利レジーム") + '</section><section id="t-post1">p</section>'
        + '<!-- B --><section id="t-blue"><div class="msec"><div class="msec-l">④ 投稿用</div></div><div class="postwrap">img</div></section><!-- /B -->'
        + '<section id="t-stage">s</section><section id="t-find">' + c("条件で探す", ' id="finder"') + "<script>document.getElementById('q').x=1</script></section>"
        + '<section id="t-narr">' + c("セクター", ' id="nv-sec-us"') + "</section><section id='t-jev' class='j'>j</section></body></html>")


def seg(page, tab):
    a, b = tl._section(page, tab)
    return page[a:b]


def test_cards_move_to_the_tab_of_their_subject_and_back():
    out = tl.apply(PAGE)
    assert out != PAGE and tl.restore(out) == PAGE and tl.apply(out) == out
    assert "信用と金利" in seg(out, "t-weekly") and "信用と金利" not in re.sub("<!--.*?-->", "", seg(out, "t-market"))
    assert all(x in seg(out, "t-rs") for x in ("RSライン先行", "Top10 IN")) and "トレンド先導株" not in seg(out, "t-rs")
    assert "トレンド先導株" in seg(out, "t-lead")                       # the leaders have a tab of their own, next to RS
    assert out.index('href="#t-themes"') < out.index('href="#t-lead"') < out.index('href="#t-rs"')
    assert "全量はWeekly" not in out and "要点。全体は下の" in out
    assert out.count('data-history-key="leadership"') == 1            # the copy on Daily is gone
    assert "新しいカード" in seg(out, "t-market")                      # a card nobody listed is kept
    assert '<details class="tl-fold"><summary>サブテーマ別RSxを開く' in out


def test_groups_share_one_name_and_scripts_still_find_their_cards():
    out = tl.apply(PAGE)
    order = re.findall(r'<section\b[^>]*id=[\'"](t-[\w-]+)', out)
    assert order[order.index("t-find"):][:2] == ["t-find", "t-today"] and order.index("t-jev") == order.index("t-narr") + 1
    shown = [x for x in re.findall(r"<a\b[^>]*>.*?</a>", re.sub("<!--.*?-->", "", out)) if "tl-hid" not in x]
    assert len(shown) == len(TABS) + 1 - 2 and any("銘柄を探す" in x for x in shown)
    assert any("#t-movers" in x for x in shown)                       # Movers is a tab of its own (2027-01-01)
    assert out.index("id='q'") < out.index("getElementById('q')")
    assert ":is(#t-narr,#nv-sec-us) .nv-a" in out and "#t-narr-x{" in out
    assert "投稿用" not in re.sub("<!--.*?-->", "", out) and "img" in seg(out, "t-post1")


def test_the_page_is_left_alone_when_something_does_not_add_up(capsys):
    twice = PAGE.replace(c("金利レジーム"), c("金利レジーム") * 2)
    assert tl.apply(twice) == twice and "left as it was" in capsys.readouterr().out
    assert tl.apply("<p>x</p>") == "<p>x</p>" and tl.restore("x") == "x"


def test_a_missing_module_only_leaves_its_card_out():
    page = re.sub(r'<section id="t-stage">.*?</section>', "", PAGE).replace(c("トレンド先導株", ' id="mc57-trend-leaders"'), "")
    out = tl.apply(page)
    assert out != page and tl.restore(out) == page and 'id="t-lead"' in out


def test_the_published_page_and_the_jev_candidates():
    page = (ROOT / "source-mc57.html").read_text(encoding="utf-8")
    plain = tl.restore(page)
    out = tl.apply(plain)
    assert tl.restore(out) == plain        # an unexpected card leaves the page as it was; it must not stop the refresh
    from render_jev_ranking import source_hash
    assert source_hash(out) == source_hash(plain)
    from run_jev_live_shadow import tab_candidates
    assert tab_candidates(tl.restore(out)) == tab_candidates(plain)
    text = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", "", out, flags=re.S)
    ids = re.findall(r'\bid="([\w-]+)"', text)
    old = re.findall(r'\bid="([\w-]+)"', re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", "", plain, flags=re.S))
    old = [x for x in old if not x.endswith("-msec")]          # the old section headers are replaced
    assert not set(old) - set(ids) and sorted(x for x in ids if ids.count(x) > 1) == sorted(x for x in old if old.count(x) > 1)


def test_new_tabs_are_in_the_tab_order():
    import tab_order
    assert set(tl.NEW) <= set(tab_order.ORDER)
    for tab, (_, before) in tl.NEW.items():
        assert tab_order.ORDER.index(tab) + 1 == tab_order.ORDER.index(before)
