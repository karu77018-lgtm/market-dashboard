"""The order of the tabs is decided in one place and survives the modules' own insertions."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tab_order as to  # noqa: E402


def page(*ids, extra=""):
    a = "".join(f'<!-- X_NAV_START --><a class="tabx" href="#{i}">{i}</a><!-- X_NAV_END -->' if i == "t-blue" else f'<a class="tabx" href="#{i}">{i}</a>' for i in ids)
    return f'<body><nav>{a}{extra}</nav><a href="#t-port">x</a></body>'


def order(t):
    return re.findall(r'href="#(t-[\w-]+)"', t[:t.index("</nav>")])


def test_listed_order_unknown_tabs_before_the_archive_and_markers_travel():
    out = to.apply(page("t-port", "t-rs", "t-new", "t-blue", "t-alloc", "t-market"))
    assert order(out) == ["t-market", "t-alloc", "t-blue", "t-rs", "t-new", "t-port"]
    assert '<!-- X_NAV_START --><a class="tabx" href="#t-blue">t-blue</a><!-- X_NAV_END -->' in out
    assert to.apply(out) == out


def test_an_unexpected_navigation_is_left_alone():
    for p in (page("t-rs", "t-market", extra="<b>?</b>"), page("t-rs", "t-rs"), "<nav>n</nav>", "<p>none</p>"):
        assert to.apply(p) == p


def test_every_tab_of_the_published_page_is_listed():
    ids = order((ROOT / "source-mc57.html").read_text(encoding="utf-8"))
    assert set(ids) <= set(to.ORDER) | {to.LAST}  # Narrative is absent when its data did not load
