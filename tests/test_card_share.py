import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import card_share  # noqa: E402


def test_apply_is_idempotent_and_placed():
    page = "<html><head><title>x</title></head><body><section id=\"t-market\"><div class=\"card\">a</div></section></body></html>"
    out = card_share.apply(page)
    assert out.count(card_share.STYLE_ID) == 1 and out.count(card_share.SCRIPT_ID) == 1
    assert out.index(card_share.STYLE_ID) < out.index("</head>") and out.index(card_share.SCRIPT_ID) < out.index("</body>")
    assert card_share.apply(out) == out
    assert "#t-post1" in out          # the Publish tab keeps its own share buttons
    assert card_share.apply("no page") == "no page"
