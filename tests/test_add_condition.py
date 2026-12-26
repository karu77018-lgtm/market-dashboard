"""買い増しは値幅が縮んでいる時だけ（2026-12-28の終値から）"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rules_tab  # noqa: E402
import swing_allocation as sa  # noqa: E402
import track_portfolio as tp  # noqa: E402
import track_record as tr  # noqa: E402


@pytest.mark.parametrize("day,ratio,want", [("2026-12-24", 1.5, True), ("2026-12-24", None, True), ("2026-12-28", 0.9, True),
                                           ("2026-12-28", 0.9001, False), ("2026-12-28", None, False)])
def test_cutover_and_threshold(day, ratio, want):
    assert sa.add_allowed(day, ratio) is want


def _bars(end, rng_last):
    """100 flat sessions; the last ten have the given daily range, the last close is +11%."""
    d = pd.bdate_range(end=end, periods=100)
    r = np.r_[np.full(90, 0.04), np.full(10, rng_last)]
    c = np.full(100, 100.0)
    c[-1] = 111.0
    low = c / (1 + r / 2)
    return pd.DataFrame({"open": c, "high": low * (1 + r), "low": low, "close": c}, index=d)


@pytest.mark.parametrize("end,rng,want", [("2026-12-29", 0.02, 1), ("2026-12-29", 0.06, 0), ("2026-12-24", 0.06, 1)])
def test_model_portfolio_and_signal_record_agree(end, rng, want):
    g = _bars(end, rng)
    day, prev, first = (str(g.index[k].date()) for k in (-1, -2, -5))
    pf = tp.new_portfolio(prev)
    pf["positions"]["AAA"] = {"signal": first, "entry_day": first, "entry": 100.0, "stop": 92.0, "shares": 0.002, "invested": 0.2,
                              "adds": 0, "unit": 0.2, "triggered": [], "pending_add": 0, "pending_exit": False, "ema": 95.0,
                              "last": 100.0, "days": 3}
    tp.step(pf, day, prev, {"open": 100.0, "close": 100.0}, None, {"AAA": g})
    p = pf["positions"]["AAA"]
    assert p["pending_add"] == want and p["triggered"] == [0]
    s = tr.advance({"ticker": "AAA", "session": first, "status": "約定待ち"}, g, {})
    assert s["pending_add"] == want and s["triggered"] == [0]


def test_ratio_is_the_screeners_own():
    g = _bars("2026-12-29", 0.02)
    r = g["high"] / g["low"] - 1
    want = r.rolling(10).mean().iloc[-1] / r.rolling(50).mean().iloc[-1]
    assert sa.range_ratio(g["high"], g["low"]).iloc[-1] == pytest.approx(want)
    assert tp._ratio({"AAA": g}, "AAA", str(g.index[-1].date())) == pytest.approx(want)
    assert tp._ratio({"AAA": g[["open", "low", "close"]]}, "AAA", str(g.index[-1].date())) is None


def test_rules_tab_states_it():
    h = rules_tab.rules_html()
    for x in ("値幅が縮んでいれば（10日÷50日が0.9以下）", "+3.02R（22回）", "その回は足さない", "2026年12月28日の終値から"):
        assert x in h
