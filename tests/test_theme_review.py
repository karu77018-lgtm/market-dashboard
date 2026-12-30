"""横断テーマ monthly review: adds, pauses, returns, postpones, and never touches the picked list."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cross_themes as ct  # noqa: E402
import theme_review as tr  # noqa: E402

THEMES = [{"name": "塊", "note": "n", "members": [f"T{i}" for i in range(8)], "match": r"widget"}]
WORDS = {"T8": "Widget maker. Sells widgets.", "T9": "A bank.", "T10": "One widget."}


def frame(n=300, broken=(7,), joined=(8, 9, 10)):
    """T0-T7 picked and T8-T10 move together; ``broken`` ones go their own way."""
    g = np.random.default_rng(3)
    common, out = g.normal(0, .02, n), []
    for i in range(80):
        with_theme = (i < 8 and i not in broken) or i in joined
        c = 50 * np.exp(np.cumsum(g.normal(0, .02, n) * (.5 if with_theme else 1) + (common if with_theme else 0)))
        out.append(pd.DataFrame({"ticker": f"T{i}", "date": pd.bdate_range(end="2026-12-23", periods=n), "close": c, "high": c * 1.01, "volume": 2e6}))
    return pd.concat(out, ignore_index=True)


def words(ask):
    return {t: WORDS.get(t, "Other.") for t in ask}


def test_adds_only_what_moves_together_and_fits_and_pauses_what_stopped():
    r = tr.review(frame(), "2026-12-23", THEMES, {}, None, words)
    assert list(r["auto"]["塊"]) == ["T8"]             # T9: wrong business, T10: one mention only
    assert list(r["paused"]["塊"]) == ["T7"]
    eff = tr.effective(THEMES, r)[0]["members"]
    assert eff == [f"T{i}" for i in range(7)] + ["T8"] and len(THEMES[0]["members"]) == 8
    assert "maker" not in json.dumps(r)                 # descriptions are not stored


def test_paused_returns_and_added_leaves():
    r = tr.review(frame(), "2026-12-23", THEMES, {}, None, words)
    r2 = tr.review(frame(broken=(), joined=()), "2027-01-04", THEMES, {}, r, words)
    assert not r2["paused"] and not r2["auto"]
    assert {tuple(x[1:]) for x in r2["log"][-1]["changes"]} == {("T7", "復帰"), ("T8", "外す")} and len(r2["log"]) == 2


def test_theme_keeps_five_picked_members_and_short_history_is_left_alone():
    small = [{**THEMES[0], "members": [f"T{i}" for i in range(4)] + ["T7"]}]
    assert not tr.review(frame(), "2026-12-23", small, {}, None, words)["paused"]
    assert tr.review(frame(100), "2026-12-23", THEMES, {}, None, words) is None


def test_monthly_and_postponed_when_descriptions_fail(tmp_path, monkeypatch):
    (tmp_path / "seed").mkdir()
    assert tr.due(None, "2026-12-23") and tr.due({"session": "2026-12-29"}, "2027-01-04")
    assert not tr.due({"session": "2026-12-01"}, "2026-12-23")

    def down(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(tr, "review", down)
    assert tr.run(frame(), "2026-12-23", THEMES, {}, tmp_path) is None and not (tmp_path / tr.AUTO).exists()


def test_every_theme_has_valid_words_and_card_marks_changes():
    import re
    d = json.loads((ROOT / ct.DEFS).read_text(encoding="utf-8"))["themes"]
    assert all(re.compile(x["match"]) for x in d)
    r = tr.review(frame(), "2026-12-23", THEMES, {}, None, words)
    st = ct.compute(frame(), "2026-12-23", tr.effective(THEMES, r), {})
    st["review"] = {**{k: r[k] for k in ("session", "auto", "paused")}, "changes": r["log"][-1]["changes"]}
    page = ct.card_html(st)
    assert "T8<i>自動</i>" in page and "休止中" in page and "追加1・休止1" in page
