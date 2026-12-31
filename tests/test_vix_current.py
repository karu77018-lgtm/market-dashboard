"""2026-12-30: the page showed the previous day's VIX (15.6, the close was 16.8) after an early refresh."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_exact_source_mc57_clone as clone  # noqa: E402
import display_health as dh  # noqa: E402


def _vix(days, closes):
    c = pd.Series(closes, pd.DatetimeIndex(days), dtype=float)
    return pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c})


RECENT = _vix(["2026-12-28", "2026-12-29", "2026-12-30"], [15.43, 15.55, 16.82])


def _patched(full):
    module = SimpleNamespace(_fetch_vix_full_history=lambda existing=None: full)
    clone._install_vix_current_patch(module, "2026-12-30")
    return module._fetch_vix_full_history


def test_long_history_that_ends_a_day_early_keeps_the_session_row(capsys):
    out = _patched(_vix(["1990-01-02", "2026-12-28", "2026-12-29"], [17.2, 15.43, 15.55]))(RECENT)
    assert out["Close"].iloc[-1] == 16.82 and str(out.index[-1].date()) == "2026-12-30"
    assert len(out) == 4 and str(out.index[0].date()) == "1990-01-02" and out.index.is_monotonic_increasing
    assert "::warning" not in capsys.readouterr().out


def test_current_long_history_is_left_alone_and_a_missing_one_falls_back():
    full = _vix(["1990-01-02", "2026-12-30"], [17.2, 16.9])
    assert _patched(full)(RECENT) is full
    assert _patched(None)(RECENT) is RECENT


def test_a_vix_that_is_still_old_is_reported(capsys):
    _patched(_vix(["1990-01-02", "2026-12-29"], [17.2, 15.55]))(RECENT.iloc[:2])
    assert "::warning title=VIX not updated::^VIX: 2026-12-29 (latest 2026-12-30)" in capsys.readouterr().out


def test_page_notice_names_an_old_vix(tmp_path):
    (tmp_path / "latest-manifest.json").write_text(json.dumps({"session_date": "2026-12-30"}), encoding="utf-8")
    page = ('<header>h</header><h2>VIX反転シーケンス <span class="h2en">VIX FEAR CYCLE</span></h2>'
            '<div class="chd-now mut"><b>NORMAL</b><span>{}</span></div>')
    assert "VIX（2026-12-29時点）" in dh.apply(page.format("2026-12-29"), tmp_path)
    assert "VIX（" not in dh.apply(page.format("2026-12-30"), tmp_path)


def test_tz_aware_long_history_and_naive_session_rows_merge():
    """2026-12-31: Yahoo rate-limited ^VIX, the fallback long history was tz-aware and the build crashed."""
    aware = _vix(["1990-01-02", "2026-12-28", "2026-12-29"], [17.2, 15.43, 15.55])
    aware.index = aware.index.tz_localize("America/Chicago")
    out = _patched(aware)(RECENT)
    assert out["Close"].iloc[-1] == 16.82 and str(out.index[-1].date()) == "2026-12-30"
    assert len(out) == 4 and out.index.is_monotonic_increasing and str(out.index.tz) == "America/Chicago"
    current = _vix(["1990-01-02", "2026-12-30"], [17.2, 16.82])
    current.index = current.index.tz_localize("America/Chicago")
    assert _patched(current)(RECENT) is current
    naive_rows = _patched(_vix(["1990-01-02", "2026-12-29"], [17.2, 15.55]))
    aware_recent = RECENT.copy()
    aware_recent.index = aware_recent.index.tz_localize("America/Chicago")
    out2 = naive_rows(aware_recent)
    assert len(out2) == 3 and out2.index.tz is None and out2["Close"].iloc[-1] == 16.82
