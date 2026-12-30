"""横断テーマ card and theme corrections: data files are sound, members only where they belong, idempotent insertion."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cross_themes as ct  # noqa: E402

PAGE = ('<html><head></head><body><section id="t-themes"><div class="card" id="mc57-theme-gate"><h2>テーマ判定</h2><div>x</div></div>'
        '<div class="card" id="next"></div></section></body></html>')


def frame(n=300):
    idx = pd.bdate_range(end="2026-12-23", periods=n)
    g = np.random.default_rng(1)
    common = g.normal(0, .02, n)
    out = []
    for i in range(60):
        r = g.normal(0, .02, n) * (.3 if i < 6 else 1) + (common if i < 6 else 0)
        c = 50 * np.exp(np.cumsum(r))
        out.append(pd.DataFrame({"ticker": f"T{i}", "date": idx, "close": c, "high": c * 1.01, "volume": 2e6}))
    return pd.concat(out, ignore_index=True)


def test_definitions_are_sound():
    d = json.loads((ROOT / ct.DEFS).read_text(encoding="utf-8"))["themes"]
    assert len({x["name"] for x in d}) == len(d) and any("PQC" in x["name"] for x in d)
    for x in d:
        assert x["note"] and len(x["members"]) >= 5 and len(set(x["members"])) == len(x["members"]), x["name"]


def test_corrections_add_missing_and_replace_wrong_rows_only():
    fixes = json.loads((ROOT / ct.OVERRIDES).read_text(encoding="utf-8"))["overrides"]
    base = {"rows": [{"ticker": "CRWV", "major_theme": "1. x", "theme_id": "AIエンタープライズSaaS", "theme_name": "AIエンタープライズSaaS"},
                     {"ticker": "MU", "major_theme": "2. y", "theme_id": "メモリ/HBM", "theme_name": "メモリ/HBM"}], "note": "n"}
    got = {r["ticker"]: r for r in ct.apply_overrides(base, ROOT)["rows"]}
    assert got["CRWV"]["theme_id"] == got["CRWV"]["theme_name"] == "AIデータセンター/HPC" and got["MU"] == base["rows"][1]
    assert got["GOOGL"]["theme_id"] == "AIハイパースケーラー" and set(fixes) <= set(got)
    assert ct.apply_overrides(base, Path("/nonexistent")) is base


def test_moving_together_is_measured_and_the_card_is_idempotent():
    themes = [{"name": "塊", "note": "a", "members": [f"T{i}" for i in range(6)] + ["GONE"]},
              {"name": "寄せ集め", "note": "b<", "members": [f"T{i}" for i in range(20, 30)]}]
    st = ct.compute(frame(), "2026-12-23", themes, {})
    a, b = st["themes"]
    assert a["coh"] > .5 and abs(b["coh"]) < .15 and len(a["mem"]) == 6 and a["judged"] == 6
    once = ct.apply(PAGE, st)
    assert once == ct.apply(once, st) and once.index("mc57-theme-gate") < once.index(f'id="{ct.CARD_ID}"') < once.index('id="next"')
    assert "b&lt;" in once and ct.apply(PAGE, None) == PAGE
    assert ct.compute(frame(), "2026-12-24", themes, {}) is None


def test_one_card_on_themes_after_the_refresh_split_and_a_display_run():
    from rotation_split import apply as split
    from trend_leaders import _find_div
    page = ('<html><head></head><body><nav><a class="tabx" href="#t-rotation">Rotation</a></nav><section id="t-rotation">'
            '<div class="card" id="mc57-theme-gate"><h2>テーマ判定（3条件）</h2></div><div class="card"><h2>主導セクター・業種</h2></div>'
            '</section><footer class="disc">f</footer></body></html>')
    st = ct.compute(frame(), "2026-12-23", [{"name": "塊", "note": "a", "members": [f"T{i}" for i in range(6)]}], {})
    refreshed = split(ct.apply(page, st))
    for p in (refreshed, ct.apply(refreshed, st), ct.apply(ct.apply(refreshed, st), st)):
        assert p.count(f'id="{ct.CARD_ID}"') == 1
        assert p.index('id="t-themes"') < p.index("mc57-theme-gate\"") < _find_div(p, ct.CARD_ID) < p.index("主導セクター")
