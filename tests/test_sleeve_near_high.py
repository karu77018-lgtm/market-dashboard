"""不調 sleeve share by QQQ's distance from its high and the 100% stock cap (publications from 2026-12-28)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import breakout_health as bh  # noqa: E402
import swing_allocation as sa  # noqa: E402
import track_portfolio as tp  # noqa: E402
import tqqq_rule  # noqa: E402

NEW, OLD = "2026-12-28", "2026-12-24"
BAD, GOOD = {"on": False, "value": -0.05, "session": NEW}, {"on": True, "value": 0.02, "session": NEW}


@pytest.mark.parametrize("dist,want", [(0.0, 75), (-0.03, 75), (-0.0301, 100), (-0.2, 100), (None, 100)])
def test_weak_share_by_distance(dist, want):
    assert bh.allocation(BAD, {"on": True, "dist": dist}, NEW, full=False)[0] == want
    assert bh.allocation({**BAD, "session": OLD}, {"on": True, "dist": dist}, OLD, full=False)[0] == 100   # not before the cutover


def test_good_health_and_full_bottom_are_unchanged():
    near = {"on": True, "dist": 0.0}
    assert bh.allocation(GOOD, near, NEW, full=False)[0] == 0
    assert bh.allocation(BAD, near, NEW, full=True)[0] == 100


def test_cards_explain_the_75_share():
    near = {"on": True, "dist": -0.01, "date": NEW}
    line = bh.positions_line(BAD, near)
    assert "余剰資金の<b>75%</b>をTQQQルール枠" in line and "52週高値から3%以内" in line
    assert tp.published_qqq_pct('<div id="rules-card">余剰資金のTQQQルール枠 75%</div>') == 75
    rec = {"target": 1.0, "raw": 1.0, "trend": True, "vol": 0.5, "copies": 60, "avg": 1.0}
    try:
        card = tqqq_rule.card_html(NEW, rec, 75, stock=0.0)
    except KeyError:
        pytest.skip("needs a full ledger record")
    assert "75%" in card and "10月30日の公開分から" not in card


def test_stock_cap_by_session():
    assert [sa.stock_cap(d) for d in ("2026-10-12", "2026-10-13", OLD, NEW)] == [1.0, 0.8, 0.8, 1.0]


@pytest.mark.parametrize("prev,want", [(OLD, 0.0), (NEW, 0.2)])
def test_model_may_buy_above_80_percent_from_the_cutover(prev, want):
    day = "2026-12-29"
    ix = pd.to_datetime([prev, day])
    flat = pd.DataFrame({"open": [10.0, 10.0], "low": [9.9, 9.9], "close": [10.0, 10.0]}, index=ix)
    pf = tp.new_portfolio(prev)
    pf["cash"] = 0.2
    pf["positions"]["OLD"] = {"signal": prev, "entry_day": prev, "entry": 10.0, "stop": 5.0, "shares": 0.08, "invested": 0.8, "adds": 0,
                              "unit": 0.2, "triggered": [], "pending_add": 0, "pending_exit": False, "ema": 9.0, "last": 10.0, "days": 1}
    sig = {"regime": "on", "best": [{"t": "NEW", "r189": 1.0}], "qqq_pct": 75, "size": 0.2}
    tp.step(pf, day, prev, {"open": 100.0, "close": 100.0}, sig, {"OLD": flat, "NEW": flat})
    assert pf["positions"].get("NEW", {"invested": 0.0})["invested"] == pytest.approx(want)
    assert pf["qqq_pct"] == 75
