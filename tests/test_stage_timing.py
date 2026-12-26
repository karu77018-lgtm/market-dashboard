"""ステージ2の時期の表示：候補の印とRulesの説明（買う条件は変えない）"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rules_tab  # noqa: E402
import stage_map  # noqa: E402
import swing_screener as ss  # noqa: E402


def _frame(end="2026-12-24"):
    d = pd.bdate_range(end=end, periods=400)
    up = 50 * np.exp(np.linspace(0, .9, 400))
    turn = np.r_[np.linspace(100, 60, 370), np.linspace(62, 110, 30)]
    return pd.concat([pd.DataFrame({"ticker": t, "date": d, "close": c, "volume": 1e6}) for t, c in (("UPP", up), ("TRN", turn), ("NEW", up))
                      ]).loc[lambda x: ~((x.ticker == "NEW") & (x.date < "2026-10-01"))]


def test_chip_uses_the_stage_tab_rule_and_finished_weeks():
    f = _frame()
    rows = [{"ticker": t} for t in ("UPP", "TRN", "NEW", "NONE")]
    ss.add_stage(rows, f)
    c = f.pivot(index="date", columns="ticker", values="close").resample("W-FRI").last()
    st, _, _ = stage_map.weekly_stage(c)
    n = stage_map.weeks_in_stage(st)
    assert rows[0]["stage"] == (2, int(n["UPP"].iloc[-1])) and rows[0]["stage"][1] > 21
    assert rows[1]["stage"][0] == int(st["TRN"].iloc[-1])
    assert "stage" not in rows[2] and "stage" not in rows[3]
    mid = f[f["date"] <= "2026-12-22"]          # a running week never counts
    r = [{"ticker": "UPP"}]
    ss.add_stage(r, mid)
    assert r[0]["stage"][1] == rows[0]["stage"][1] - 1


def test_phase_cuts_and_colours():
    assert [ss.stage_phase(x) for x in (1, 7, 8, 21, 22, 60)] == ["初期", "初期", "中期", "中期", "後期", "後期"]
    assert ss._stage_chip({}) == ""
    assert " old" in ss._stage_chip({"stage": (2, 30), "missing": ["UD比"]})
    assert " old" not in ss._stage_chip({"stage": (2, 30), "missing": []})
    assert "ステージ2 初期 5週" in ss._stage_chip({"stage": (2, 5)})
    assert "ステージ1" in ss._stage_chip({"stage": (1, 3)})


def test_rules_tab_states_the_use():
    h = rules_tab.rules_html()
    for x in ("本命なら、後期でも買う", "後期で条件が1つでも足りなければ、買わない", "初期 1〜7週", "+1.81R", "買う条件は変えない"):
        assert x in h
    assert "@" not in h.split("ステージ2の時期の使い方")[1].split("4. 売買")[0]
