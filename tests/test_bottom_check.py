import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bottom_check as bc  # noqa: E402


def _ledger(verdict, ftd=None, vix_on=False, mri_on=False):
    day = {"d52": -0.2, "mri_day": "2026-11-30", "verdict": verdict, "ftd": ftd,
           "vix": 0.03, "vix_low": 0.03, "vix_on": vix_on, "skew": 0.5, "skew_low": 0.5, "skew_on": False,
           "cape": 0.4, "cape_low": 0.4, "cape_on": False, "mri": 0.3, "mri_low": 0.3, "mri_on": mri_on}
    return {"schema": bc.SCHEMA, "days": {"2026-11-30": day}, "last_day": "2026-11-30"}


def _frames(n=400, crash_at=300):
    idx = pd.bdate_range("2025-01-01", periods=n)
    c = np.linspace(100, 130, n)
    c[crash_at:crash_at + 10] = np.linspace(130, 100, 10)            # a fast fall
    c[crash_at + 10:] = 100 + np.arange(n - crash_at - 10) * 0.6      # then a steady rally
    v = np.full(n, 1e6)
    q = pd.DataFrame({"open": c, "high": c * 1.005, "low": c * 0.995, "close": c, "volume": v}, index=idx)
    m = pd.DataFrame({"vix": 0.5, "skew": 0.5, "cape": 0.5, "mri": 0.5}, index=idx)
    return q, m


def test_zone_without_ftd_waits():
    q, m = _frames()
    m.iloc[305:308] = 0.01
    st = bc.states(q, m)
    assert st["verdict"].iloc[310] == "wait"
    assert bool(st["mri_on"].iloc[310]) and bool(st["vix_on"].iloc[310])
    assert st["verdict"].iloc[100] == "none"


def test_ftd_after_zone_is_a_big_bottom():
    q, m = _frames()
    m.iloc[305:308] = 0.01
    up = q.index[318]
    q.loc[up, "close"] = q["close"].iloc[317] * 1.02                  # +2% on higher volume, day 4+
    q.loc[up, "volume"] = 3e6
    st = bc.states(q, m)
    assert "big_ftd" in set(st["verdict"].iloc[318:330])


def test_card_texts_and_placement():
    page = ('<html><head></head><body><div id="tqqq-rule-card"><div>x</div></div>'
            '<div id="bottom-alert-card">a</div><nav></nav></body></html>')
    out = bc.apply(page, _ledger("wait", vix_on=True))
    assert out.index('id="bottom-alert-card"') < out.index('id="bottom-check-card"') < out.index("<nav>")
    assert "底値圏・FTD待ち" in out and "FTDなし" in out and "−20.0%" in out and "−row" not in out
    assert out.count('id="bottom-check-card"') == 1 and bc.apply(out, _ledger("wait")).count(bc.CARD_ID) == 1
    ftd = {"date": "2026-11-25", "age": 3, "broken": False, "low": 600.0}
    assert "大底候補＋FTD" in bc.card_html(_ledger("big_ftd", ftd=ftd, mri_on=True))
    assert "FTDあり" in bc.card_html(_ledger("big_ftd", ftd=ftd, mri_on=True))
    assert bc.apply(page, {"schema": bc.SCHEMA, "days": {}}) == page


def test_mri_rows_parse():
    f = bc.mri_frame({"daily": [[20261127, 23.8, 145.9, 37.7, 0.22, 0.48, 0.35, 0.35, 7297.49],
                                [20261130, 21.9, 148.4, 37.9, 0.29, 0.56, 0.37, 0.41, 7344.73], ["bad"]]})
    assert list(f.columns) == ["vix", "skew", "cape", "mri"] and len(f) == 2
    assert abs(f.loc["2026-11-30", "mri"] - 0.41) < 1e-9
