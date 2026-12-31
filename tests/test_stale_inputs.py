"""2026-12-31: RSP and QQQE stopped a day before SPY and the card still called it today's comparison."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import build_exact_source_mc57_clone as clone  # noqa: E402
import display_health as dh  # noqa: E402
import massive_fallback as mf  # noqa: E402
import refresh_mc57 as rm  # noqa: E402

DAYS = ["2026-12-28", "2026-12-29", "2026-12-30"]


def _rows(days, close):
    return [{"date": d, "open": close, "high": close, "low": close, "close": close, "volume": 1.0} for d in days]


def test_a_missing_current_bar_is_added_for_every_shown_etf(monkeypatch, tmp_path):
    market = {"series": {"QQQ": _rows(DAYS, 1), "SPY": _rows(DAYS, 1), "RSP": _rows(DAYS[:2], 217.38),
                         "QQQE": _rows(DAYS[:2], 114.94), "HYG": _rows(DAYS, 76.0)}}
    asked = []

    def bars(symbols, day, **kw):
        asked.extend(symbols)
        return {"RSP": _rows([day], 215.38)[0], "QQQE": _rows(["2026-12-29"], 9.0)[0]}      # QQQE: wrong date, not used

    monkeypatch.setattr(rm.la, "download_market_inputs", lambda *a, **k: market)
    monkeypatch.setattr(rm.mf, "tradingview_daily_bars", bars)
    out = rm.market_inputs(DAYS[-1], "x", sessions=DAYS, cache_path=tmp_path / "c.json", etf_bars=None)["series"]
    assert sorted(asked) == ["QQQE", "RSP"]
    assert out["RSP"][-1]["date"] == DAYS[-1] and out["RSP"][-1]["close"] == 215.38
    assert out["QQQE"][-1]["date"] == "2026-12-29" and len(out["HYG"]) == 3


def test_equal_weight_and_sector_etfs_have_a_second_source():
    assert {"RSP", "QQQE", "HYG", "XLK", "XLE"} <= set(mf.TRADINGVIEW_CURRENT_ONLY)
    assert not set(mf.TRADINGVIEW_CURRENT_ONLY) & set(mf.TRADINGVIEW_DAILY_BARS)


def test_what_is_still_old_is_named_on_the_page(tmp_path, capsys):
    f = lambda days: pd.DataFrame({"Close": 1.0}, pd.DatetimeIndex(days))
    stale = clone.stale_inputs({"QQQ": f(DAYS), "RSP": f(DAYS[:2]), "JPY=X": f(DAYS[:1])}, DAYS[-1])
    assert stale == {"RSP": "2026-12-29"}
    page = tmp_path / "p.html"
    page.write_text("<html><head></head><body><header>h</header></body></html>", encoding="utf-8")
    clone.mark_stale_inputs(page, stale)
    assert "::warning title=market input not updated::RSP: 2026-12-29" in capsys.readouterr().out
    (tmp_path / "latest-manifest.json").write_text(json.dumps({"session_date": DAYS[-1]}), encoding="utf-8")
    text = page.read_text(encoding="utf-8")
    assert "RSP（2026-12-29時点）" in dh.apply(text, tmp_path)
    from bs4 import BeautifulSoup
    assert "RSP（2026-12-29時点）" in dh.apply(str(BeautifulSoup(text, "html.parser")), tmp_path)
    clone.mark_stale_inputs(page, {})
    assert page.read_text(encoding="utf-8") == text
