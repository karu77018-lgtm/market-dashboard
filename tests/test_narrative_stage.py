import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from narrative_stage import basket_index, confirmed_stage, features, raw_stage  # noqa: E402
import narrative_tab  # noqa: E402


def _series(rets, start="2020-01-01"):
    idx = pd.bdate_range(start, periods=len(rets))
    return pd.Series(np.cumprod(1 + np.asarray(rets)), index=idx)


def test_confirmed_stage_needs_three_sessions():
    raw = pd.Series(["浸透"] * 5 + ["疑い"] * 2 + ["浸透"] + ["疑い"] * 3)
    conf = confirmed_stage(raw)
    assert list(conf[:8]) == ["浸透"] * 8          # two noisy days do not flip
    assert conf.iloc[-1] == "疑い"                   # three in a row do


def test_strong_uptrend_is_accepted_or_hot_and_crash_is_broken():
    n = 700
    bench = _series(np.full(n, 0.0002))
    rng = np.random.default_rng(1)
    up = _series(0.0015 + rng.normal(0, 0.004, n))
    st = raw_stage(features(up, bench)).dropna()
    assert st.iloc[-50:].isin(["浸透", "過熱"]).mean() >= 0.8
    down = _series(np.r_[np.full(400, 0.001), np.full(300, -0.003)] + rng.normal(0, 0.01, n))
    st2 = raw_stage(features(down, bench)).dropna()
    assert st2.iloc[-1] == "崩壊"


def test_basket_waits_for_late_members():
    idx = pd.bdate_range("2021-01-01", periods=5)
    close = pd.DataFrame({"A": [1, 1.1, 1.21, 1.331, 1.4641], "B": [np.nan, np.nan, 10, 10, 10]}, index=idx)
    b = basket_index(close, ["A", "B"])
    assert abs(b.iloc[2] / b.iloc[1] - 1.1) < 1e-9      # B not counted before it trades
    assert abs(b.iloc[3] / b.iloc[2] - 1.05) < 1e-9     # then equal weight


def test_insert_is_idempotent():
    page = "<html><head></head><body><nav><a class=\"tabx\" href=\"#t-movers\">M</a></nav><footer class='disc'>x</footer></body></html>"
    once = narrative_tab.insert(page, narrative_tab.SEC_START + "<section id='t-narr'></section>" + narrative_tab.SEC_END)
    twice = narrative_tab.insert(once, narrative_tab.SEC_START + "<section id='t-narr'></section>" + narrative_tab.SEC_END)
    assert once == twice
    assert once.count('href="#t-narr"') == 1 and once.index('#t-narr') < once.index('#t-movers')


def test_positions_tickers_groups():
    sec = ('<section id="t-alloc"><div class="sw-sec"><span>次の候補<small>x</small></span></div>'
           '<div data-tkone="MRNA"></div><h2>拾う枠（監視）<span>y</span></h2><div data-tkone="GKOS"></div>'
           '<div data-tkone="MRNA"></div></section>')
    assert narrative_tab.positions_tickers(sec) == [("MRNA", "次の候補"), ("GKOS", "拾う枠（監視）")]
