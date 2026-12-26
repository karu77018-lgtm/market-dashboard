"""First-buy size by QQQ's distance from its 52-week closing high (publications from 2026-12-28)."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import swing_allocation as sa  # noqa: E402
import swing_screener as ss  # noqa: E402
import track_portfolio as tp  # noqa: E402
import track_record as tr  # noqa: E402

NEW, OLD = "2026-12-28", "2026-12-24"


def test_weight_by_distance_and_date():
    assert sa.entry_weight(OLD, 0.0) == sa.entry_weight(OLD, -0.3) == sa.INITIAL_WEIGHT
    assert sa.entry_weight(NEW, 0.0) == sa.entry_weight(NEW, -0.02) == sa.WEIGHT_NEAR_HIGH
    assert sa.entry_weight(NEW, -0.0201) == sa.WEIGHT_BASE == 0.20
    assert sa.entry_weight(NEW, None) == sa.entry_weight(NEW, float("nan")) == sa.WEIGHT_NEAR_HIGH


def _regime(tmp_path, last):
    rows = [{"date": f"2025-{i:03d}", "close": 100.0} for i in range(259)] + [{"date": NEW, "close": last}]
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"series": {"QQQ": rows}}))
    return ss.regime_from_market(f, None)


def _card(reg, session):
    return ss.card_html({"regime": reg, "session": session, "universe": 1, "selected": 0, "core": [], "watch": [], "ep": [], "late": []})


def test_card_publishes_the_size_and_the_record_keeps_it(tmp_path):
    reg = {"on": True, "close": 95.0, "ma": 90.0, "date": NEW, "dist": -0.05}
    html = _card(reg, NEW)
    assert tr.card_size(html) == pytest.approx(0.20) and "初回の大きさ 総資産の20%" in html
    near = _card({**reg, "dist": -0.01}, NEW)
    assert tr.card_size(near) == pytest.approx(1 / 12, abs=1e-6) and "1/12（約8.3%）" in near
    before = _card(reg, OLD)
    assert tr.card_size(before) is None and "12/28の判定から：初回の大きさ" in before
    led = tr.new_ledger() if hasattr(tr, "new_ledger") else {"sessions": {}, "failures": [], "rule": sa.RULE_ID}
    tr.record(led, html, NEW, {})
    assert led["sessions"][NEW]["size"] == pytest.approx(0.20)
    led2 = {"sessions": {}, "failures": [], "rule": sa.RULE_ID}
    tr.record(led2, before, OLD, {})
    assert "size" not in led2["sessions"][OLD]


def test_distance_uses_the_52_week_closing_high(tmp_path):
    assert _regime(tmp_path, 97.0)["dist"] == pytest.approx(-0.03)
    assert _regime(tmp_path, 105.0)["dist"] == 0


@pytest.mark.parametrize("prev,size,want", [(OLD, None, 1 / 6), (OLD, 0.2, 1 / 6), (NEW, 0.2, 0.2), (NEW, 1 / 12, 1 / 12), (NEW, None, 1 / 12)])
def test_model_buys_the_published_size(prev, size, want):
    day = "2026-12-29"
    bars = {"AAA": pd.DataFrame({"open": [10.0, 10.0], "low": [9.9, 9.9], "close": [10.0, 10.5]}, index=pd.to_datetime([prev, day]))}
    sig = {"regime": "on", "best": [{"t": "AAA", "r189": 1.0}], "qqq_pct": 0}
    if size is not None:
        sig["size"] = size
    pf = tp.new_portfolio(prev)
    tp.step(pf, day, prev, {"open": 100.0, "close": 100.0}, sig, bars)
    assert pf["positions"]["AAA"]["invested"] == pytest.approx(want)
    assert pf["positions"]["AAA"]["unit"] == pytest.approx(want)
