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
    return {t: (WORDS.get(t, "Other."), "x") for t in ask}


def review(f, session, themes, prev=None, **k):
    r = tr.review(f, session, themes, {}, prev, profiles=k.pop("profiles", words), **k)
    return r if r is None else r[0]


def test_adds_only_what_moves_together_and_fits_and_pauses_what_stopped():
    r = review(frame(), "2026-12-23", THEMES, None)
    assert list(r["auto"]["塊"]) == ["T8"]             # T9: wrong business, T10: one mention only
    assert list(r["paused"]["塊"]) == ["T7"]
    eff = tr.effective(THEMES, r)[0]["members"]
    assert eff == [f"T{i}" for i in range(7)] + ["T8"] and len(THEMES[0]["members"]) == 8
    assert "maker" not in json.dumps(r)                 # descriptions are not stored


def test_paused_returns_and_added_leaves():
    r = review(frame(), "2026-12-23", THEMES, None)
    r2 = review(frame(broken=(), joined=()), "2027-01-04", THEMES, r)
    assert not r2["paused"] and not r2["auto"]
    assert {tuple(x[1:]) for x in r2["log"][-1]["changes"]} == {("T7", "復帰"), ("T8", "外す")} and len(r2["log"]) == 2


def test_theme_keeps_five_picked_members_and_short_history_is_left_alone():
    small = [{**THEMES[0], "members": [f"T{i}" for i in range(4)] + ["T7"]}]
    assert not review(frame(), "2026-12-23", small, None)["paused"]
    assert review(frame(100), "2026-12-23", THEMES, None) is None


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
    r = review(frame(), "2026-12-23", THEMES, None)
    st = ct.compute(frame(), "2026-12-23", tr.effective(THEMES, r), {})
    st["review"] = {**{k: r[k] for k in ("session", "auto", "paused")}, "changes": r["log"][-1]["changes"]}
    page = ct.card_html(st)
    assert "T8<i>自動</i>" in page and "休止中" in page and "追加1・休止1" in page


def test_dictionary_theme_switches_on_and_off_without_a_hand_made_list():
    dic = [{"name": "辞書", "note": "n", "match": "gizmo"}, {"name": "ばらばら", "note": "n", "match": "scatter"}]

    def prof(ask):
        def text(t):
            i = int(t[1:])
            return "Gizmo gizmo." if i < 9 else "Scatter scatter." if 20 <= i < 30 else "Other."
        return {t: (text(t), t) for t in ask}
    ind = {f"T{i}": f"i{i % 9}" for i in range(80)}
    far = [{"name": "別", "note": "n", "members": [f"T{i}" for i in range(40, 48)]}]
    r = review(frame(broken=()), "2026-12-23", far, dictionary=dic, industry=ind, profiles=prof)
    assert [x["name"] for x in r["themes"]] == ["辞書"] and set(r["themes"][0]["members"]) == {f"T{i}" for i in range(9)}
    assert "別" in r["resting"]                                     # a list that does not move together is folded away
    assert [x["name"] for x in tr.effective(far, r)] == ["辞書"]
    gone = review(frame(broken=range(8), joined=()), "2027-01-04", far, r, dictionary=dic, industry=ind, profiles=prof)
    assert not gone["themes"] and ["辞書", "", "終了"] in gone["log"][-1]["changes"]


def test_stored_words_are_enough_when_yahoo_is_down():
    first = tr.review(frame(), "2026-12-23", THEMES, {}, None, profiles=words)
    again = tr.review(frame(), "2026-12-23", THEMES, {}, None, words=first[1], profiles=lambda ask: {})
    assert again[0]["auto"] == first[0]["auto"] and again[1]["rows"] == first[1]["rows"]


def test_half_covered_words_switch_nothing_on_and_the_review_goes_on():
    dic = [{"name": "辞書", "note": "n", "match": "widget"}]
    half = review(frame(), "2026-12-23", THEMES, dictionary=dic, profiles=lambda ask: {t: ("Widget widget.", "x") for t in ask[:40]})
    assert half["pending"] and not half["themes"]
    assert tr.due(half, "2026-12-24") and not tr.due({**half, "pending": False}, "2026-12-24") and not tr.due(half, "2026-12-23")


def test_dictionary_is_sound():
    import re
    d = json.loads((ROOT / tr.DICT).read_text(encoding="utf-8"))["themes"]
    names = {x["name"] for x in d} | {x["name"] for x in json.loads((ROOT / ct.DEFS).read_text(encoding="utf-8"))["themes"]}
    assert len(names) == len(d) + 22 and all(x["note"] and re.compile(x["match"]) for x in d)


def test_words_are_renewed_after_a_dictionary_edit(tmp_path, monkeypatch):
    (tmp_path / "seed").mkdir()
    (tmp_path / ct.DEFS).write_text(json.dumps({"themes": THEMES}), encoding="utf-8")
    monkeypatch.setattr(tr.refresh_words, "__defaults__", (words, tr.REFRESH))
    for match in ("bank", "bank|other"):
        (tmp_path / tr.DICT).write_text(json.dumps({"themes": [{"name": "辞書", "note": "n", "match": match}]}), encoding="utf-8")
        assert tr.cover_words(frame(), tmp_path, "2026-12-23") == 1.0
    rows = json.loads((tmp_path / tr.WORDS).read_text(encoding="utf-8"))["rows"]
    assert rows["T20"]["hits"] == {"辞書": 1} and rows["T8"]["hits"] == {"塊": 2}
