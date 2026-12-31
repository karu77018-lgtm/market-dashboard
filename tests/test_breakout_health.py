from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import breakout_health as bh  # noqa: E402
import swing_screener as ss  # noqa: E402


def _walk(n=400, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2024-01-01", periods=n)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.001, 0.02, n))), index=idx)
    return c * 1.01, c * 0.99, c


def test_weekly_sar_lookup_matches_truncated_state():
    h, l, c = _walk()
    cache: dict = {}
    for k in range(80, len(c), 7):
        day = c.index[k]
        up, _ = ss.weekly_sar_state(h.iloc[:k + 1], l.iloc[:k + 1], c.iloc[:k + 1])
        assert bh._sar_up_at(cache, "X", {"X": h}, {"X": l}, {"X": c}, day) == bool(up), day


def test_weekly_sar_counts_a_week_that_ends_on_thursday():
    """2024-03-29 was Good Friday: the week is complete on Thursday 28, for the screener and the breakout health alike."""
    idx = pd.DatetimeIndex([d for d in pd.bdate_range("2023-06-01", "2024-03-28") if d != pd.Timestamp("2023-07-04")])
    c = pd.Series(np.r_[np.linspace(150, 100, len(idx) - 4), 140, 150, 160, 170], idx)      # the last week breaks upward
    h, l = c * 1.01, c * 0.99
    assert ss.weekly_sar_state(h[:-1], l[:-1], c[:-1])[0] is False                         # Wednesday: still last week's state
    assert ss.weekly_sar_state(h, l, c)[0] is True
    assert [bh._sar_up_at({}, "X", {"X": h}, {"X": l}, {"X": c}, d) for d in idx[-2:]] == [False, True]


def test_allocation_rule():
    on, off = {"on": True, "value": 0.05}, {"on": False, "value": -0.02}
    # 2026-10-30 rule: 不調 100% whatever the 200-day line, 好調 0% (cash)
    assert bh.allocation(off, {"on": True}, "2026-10-30", full=False)[0] == 100
    assert bh.allocation(off, {"on": False}, "2026-10-30", full=False)[0] == 100
    assert bh.allocation(off, None, "2026-10-30", full=False)[0] == 100
    assert bh.allocation(on, {"on": True}, "2026-10-30", full=False)[0] == 0
    assert bh.allocation(None, {"on": True}, "2026-10-30", full=False)[0] == 0
    # earlier publications keep the rule they were published with
    assert bh.allocation(off, {"on": True}, "2026-10-28", full=False)[0] == 100
    assert bh.allocation(off, {"on": False}, "2026-10-28", full=False)[0] == 60     # v6 kept 60% under the 200-day line
    assert bh.allocation(off, {"on": False}, "2026-10-29", full=False)[0] == 50
    assert bh.allocation(on, {"on": True}, "2026-10-20", full=False)[0] == 60
    assert bh.allocation(on, {"on": True}, "2026-10-29", full=False)[0] == 50
    assert bh.allocation(on, {"on": True}, "2026-10-30", full=True)[0] == 100       # 大底フル


def test_daily_card_and_positions_line():
    health = {"session": "2026-10-01", "value": -0.028, "n": 40, "on": False, "since": "2026-08-20",
              "history": [("2026-09-%02d" % d, v, 40) for d, v in ((1, 0.01), (2, -0.01), (3, -0.028))]}
    page = '<section id="t-market"><div class="card"><div class="chd"><h2>リーダーの強さ<span>x</span></h2></div></div></section>'
    out = bh.apply_daily(page, health, {"on": True})
    assert out.index(bh.CARD_ID) < out.index("リーダーの強さ")
    assert "−2.8%" in out and "不調" in out and '今日の余剰資金：<b class="big">100%</b> をTQQQルール枠へ' in out
    assert "勢い株が報われていない" in out and "+1.5%を超えると（今はあと4.3pt）好調に戻り" in out and "読み方と根拠" in out
    assert bh.apply_daily(out, health, {"on": True}) == out
    assert bh.apply_daily("<html></html>", health, None) == "<html></html>"
    line = bh.positions_line(health, {"on": False})
    assert "不調" in line and "50%" in line          # session 2026-10-01 is before the v6 cutover
    assert bh.positions_line(None, None) == ""


def test_allocation_keeps_v5_share_for_publications_before_the_cutover():
    on = {"on": True, "value": 0.05}
    assert bh.allocation(on, {"on": True, "date": "2026-10-12"})[0] == 50
    assert bh.allocation(on, {"on": True, "date": "2026-10-13"})[0] == 60
    assert bh.allocation(on, {"on": True}, "2026-10-12")[0] == 50
    assert bh.allocation({"on": False, "value": -0.01}, {"on": True, "date": "2026-10-12"})[0] == 100


def test_card_wording_for_unavailable_health_and_regime_off():
    na = {"session": "2026-10-14", "value": None, "n": 2, "on": None, "since": None, "history": []}
    card = bh.daily_card(na, {"on": True, "date": "2026-10-14"})
    assert "0営業日" not in card and "判定できない" in card
    bad = {"session": "2026-10-14", "value": -0.01, "n": 20, "on": False, "since": "2026-10-01", "history": []}
    line = bh.positions_line(bad, {"on": False, "date": "2026-10-14"})
    assert "0%をまたぐと切り替え" not in line and "比率は同じ" in line


def test_unknown_regime_is_not_shown_as_below_the_line():
    good = {"session": "2026-10-14", "value": 0.02, "n": 20, "on": True, "since": "2026-10-01", "history": []}
    line = bh.positions_line(good, None)
    assert "地合いが取れない" in line and "200日線より下" not in line
    card = bh.daily_card(good, None)
    assert "地合い（QQQの200日線）が取れない間は" in card and "回復したら" not in card


def test_streak_is_a_lower_bound_at_the_window_edge_and_no_legend_without_chart():
    hist = [("2025-10-%02d" % d, 0.01, 20) for d in range(1, 29)]
    long = {"session": hist[-1][0], "value": 0.01, "n": 20, "on": True, "since": hist[0][0], "history": hist}
    card = bh.daily_card(long, {"on": True, "date": hist[-1][0]})
    assert "28営業日以上" in card and "1年以上前から" in card and "2年分" in card
    empty = {**long, "history": [], "since": "2025-10-10"}
    card = bh.daily_card(empty, {"on": True, "date": hist[-1][0]})
    assert "2年分" not in card and "推移はまだ描けない" in card


def test_hysteresis_stays_weak_until_above_recover():
    vals = [0.01, -0.001, 0.005, 0.014, None, 0.016, 0.002, -0.0001]
    assert bh.hysteresis(vals) == [True, False, False, False, False, True, True, False]


def _card(**kw):
    h = {"session": "2026-12-30", "value": -0.0996, "n": 44, "on": False, "since": "2026-10-19",
         "history": [("2026-12-29", -0.0902, 45), ("2026-12-30", -0.0996, 44)],
         "months": {"2026-10": 34, "2026-09": 8, "2026-12": 2}, "added": 0, "dropped": 1,
         "breakouts": {"today": 3, "mean20": 6.2, "mean252": 12.1, "days": 252}, **kw}
    return bh.daily_card(h, {"on": False, "date": "2026-12-30"})


def test_card_says_which_months_and_whether_old_results_only_left():
    card = _card()
    assert "9月8件・10月34件・12月2件" in card
    assert "−9.0%→−10.0%：新しい結果はなく、古い1件が抜けただけ" in card
    assert "今日3件・20日平均6.2件・1年平均12.1件" in card
    assert "新しい結果2件が入り、古い1件が抜けた" in _card(added=2)
    assert "新しい結果2件が入った" in _card(added=2, dropped=0)
    assert "のまま：新しい結果も抜けた分もない" in _card(added=0, dropped=0)
    old = _card(months=None, added=None, dropped=None, breakouts=None)      # a state saved before these fields existed
    assert "いつの結果か" not in old and "前日からの変化" not in old and "高値を抜けた銘柄（参考）" not in old


def test_breakouts_count_each_name_once_per_20_sessions_and_only_liquid_names():
    n = 240
    idx = pd.bdate_range("2025-01-01", periods=n)
    flat = np.full(n, 50.0)
    up = flat.copy(); up[-1] = 55                    # breaks out today
    run = flat.copy(); run[-6:] = np.arange(55, 61)  # broke out five sessions ago and keeps rising
    c = pd.DataFrame({"UP": up, "RUN": run, "THIN": up, "FLAT": flat}, idx)
    v = pd.DataFrame({t: np.full(n, 1e4 if t == "THIN" else 1e6) for t in c}, idx)
    out = bh.count_breakouts(c, c * 1.001, v)
    assert out["today"] == 1 and abs(out["mean20"] - 2 / 20) < 1e-9
    assert bh.count_breakouts(c.iloc[:100], c.iloc[:100], v.iloc[:100]) is None


def test_makeup_matches_the_value(monkeypatch):
    """months / added / dropped describe exactly the signals averaged into today's and yesterday's value."""
    n = 420
    idx = pd.bdate_range("2024-01-01", periods=n)
    rng = np.random.default_rng(3)
    names = ["A", "B", "C"]
    close = pd.DataFrame({t: 50 * np.exp(np.cumsum(rng.normal(0, .01, n))) for t in names}, idx)
    fires = pd.DataFrame(rng.random((n, 3)) < .2, idx, names)
    frame = pd.concat([pd.DataFrame({"ticker": t, "date": idx, "open": close[t], "high": close[t] * 1.01,
                                     "low": close[t] * .99, "close": close[t], "volume": 1e6}) for t in names])
    monkeypatch.setattr(ss, "_states", lambda c, h, l, v: lambda k: {"signal": fires.iloc[k]})
    monkeypatch.setattr(bh, "_sar_up_at", lambda *a: True)
    monkeypatch.setattr(ss, "structure_pivot", lambda h, l: (float("nan"), float("nan")))
    out = bh.compute(frame)
    assert sum(out["months"].values()) == out["n"] == out["history"][-1][2]
    assert out["history"][-1][2] - out["history"][-2][2] == out["added"] - out["dropped"]
    assert out["added"] == int(fires.iloc[n - 1 - bh.HORIZON].sum())
