from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import refresh_mc57  # noqa: E402


def test_stock_ohlcv_reuses_only_exact_target_session_cache(tmp_path: Path, monkeypatch):
    target = "2026-09-28"
    output = tmp_path / "ohlcv.csv"
    rows = []
    for ticker, close in (("AAA", 10.0), ("BBB", 20.0)):
        rows.append({
            "ticker": ticker, "date": target, "open": close, "high": close,
            "low": close, "close": close, "volume": 1000,
            "is_complete": True, "split_checked": True, "split_anomaly": False,
        })
    pd.DataFrame(rows).to_csv(output, index=False)

    def unexpected_download(*args, **kwargs):
        raise AssertionError("same-session cached tickers should not be downloaded")

    monkeypatch.setattr(refresh_mc57.la, "_download", unexpected_download)
    stats = refresh_mc57.stock_ohlcv(["AAA", "BBB"], target, output, chunk_size=1)

    assert stats["target_session_coverage"] == 1.0
    assert stats["target_session_fresh"] == 0
    assert stats["target_session_same_day_cache"] == 2
    assert stats["failed_tickers"] == []


def test_resolve_refresh_sessions_blocks_provider_regression():
    sessions = [f"2026-09-{day:02d}" for day in range(2, 26)]
    resolved, target, observed = refresh_mc57.resolve_refresh_sessions(
        sessions[-20:], "2026-09-28", count=20
    )

    assert observed == "2026-09-25"
    assert target == "2026-09-28"
    assert resolved[-1] == "2026-09-28"
    assert len(resolved) == 20


def test_mc57_prices_fills_only_missing_current_bar_from_tradingview(monkeypatch):
    target = "2026-09-28"
    dates = pd.to_datetime(["2026-09-25"])

    monkeypatch.setattr(refresh_mc57, "MC57_ETFS", ["SMH", "QQQE"])
    monkeypatch.setattr(
        refresh_mc57.yf,
        "download",
        lambda **kwargs: pd.DataFrame({
            ("Adj Close", "SMH"): [590.0],
            ("Adj Close", "QQQE"): [118.0],
        }, index=dates),
    )
    monkeypatch.setattr(refresh_mc57.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(
        refresh_mc57.la,
        "fetch_tradingview_current_closes",
        lambda symbols: {"SMH": 600.0, "QQQE": 120.0},
    )

    close = refresh_mc57.mc57_prices(target)

    assert close.at[pd.Timestamp(target), "SMH"] == 600.0
    assert close.at[pd.Timestamp(target), "QQQE"] == 120.0
    assert close.at[pd.Timestamp("2026-09-25"), "SMH"] == 590.0


def test_missing_recent_sessions_detects_dropped_middle_session():
    sessions = ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]
    dates = pd.to_datetime([s for s in sessions if s != "2026-12-22"])
    assert refresh_mc57.missing_recent_sessions(dates, "2026-12-23", sessions) == ["2026-12-22"]


def test_missing_recent_sessions_uses_calendar_when_provider_list_has_the_same_hole():
    sessions = ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-23"]
    dates = pd.to_datetime(sessions)
    assert refresh_mc57.missing_recent_sessions(dates, "2026-12-23", sessions) == ["2026-12-22"]


def test_missing_recent_sessions_ignores_holidays_and_weekends():
    sessions = ["2026-11-24", "2026-11-25", "2026-11-27", "2026-11-30"]
    dates = pd.to_datetime(sessions)
    assert refresh_mc57.missing_recent_sessions(dates, "2026-11-30", sessions) == []


def test_mc57_prices_fails_closed_on_dropped_middle_session(monkeypatch, tmp_path: Path):
    import pytest

    target = "2026-12-23"
    sessions = ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]
    dates = pd.to_datetime(["2026-12-18", "2026-12-21", "2026-12-23"])
    monkeypatch.setattr(refresh_mc57, "MC57_ETFS", ["SMH", "QQQE"])
    monkeypatch.setattr(
        refresh_mc57.yf,
        "download",
        lambda **kwargs: pd.DataFrame({
            ("Adj Close", "SMH"): [590.0, 591.0, 592.0],
            ("Adj Close", "QQQE"): [118.0, 118.5, 119.0],
        }, index=dates),
    )
    monkeypatch.setattr(refresh_mc57.time, "sleep", lambda seconds: None)
    cache = tmp_path / "mc57-prices.csv"
    with pytest.raises(RuntimeError, match="2026-12-22"):
        refresh_mc57.mc57_prices(target, cache_path=cache, sessions=sessions)
    assert not cache.exists()


def _gap_download(monkeypatch):
    dates = pd.to_datetime(["2026-12-18", "2026-12-21", "2026-12-23"])
    monkeypatch.setattr(refresh_mc57, "MC57_ETFS", ["SMH", "QQQE"])
    monkeypatch.setattr(
        refresh_mc57.yf,
        "download",
        lambda **kwargs: pd.DataFrame({
            ("Adj Close", "SMH"): [590.0, 591.0, 592.0],
            ("Adj Close", "QQQE"): [118.0, 118.5, 119.0],
        }, index=dates),
    )
    monkeypatch.setattr(refresh_mc57.time, "sleep", lambda seconds: None)


def test_mc57_prices_fills_dropped_session_from_massive(monkeypatch, tmp_path: Path):
    _gap_download(monkeypatch)
    sessions = ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]
    bars = lambda days: {"2026-12-22": {"SMH": {"c": 591.5}, "QQQE": {"c": 118.7}}}
    close = refresh_mc57.mc57_prices("2026-12-23", cache_path=tmp_path / "c.csv", sessions=sessions, etf_bars=bars)
    assert close.at[pd.Timestamp("2026-12-22"), "SMH"] == 591.5
    assert list(close.index.strftime("%Y-%m-%d")) == sessions


def test_mc57_prices_does_not_partially_fill(monkeypatch, tmp_path: Path):
    import pytest

    _gap_download(monkeypatch)
    sessions = ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]
    bars = lambda days: {"2026-12-22": {"SMH": {"c": 591.5}}}
    with pytest.raises(RuntimeError, match="2026-12-22"):
        refresh_mc57.mc57_prices("2026-12-23", cache_path=tmp_path / "c.csv", sessions=sessions, etf_bars=bars)


def test_fill_row_holes_inserts_massive_bar_in_order():
    rows = [{"date": "2026-12-21", "close": 1.0}, {"date": "2026-12-23", "close": 3.0}]
    bars = lambda days: {"2026-12-22": {"QQQ": {"o": 2.0, "h": 2.2, "l": 1.9, "c": 2.1, "v": 10}}}
    out = refresh_mc57.fill_row_holes(rows, "QQQ", ["2026-12-22"], bars)
    assert [r["date"] for r in out] == ["2026-12-21", "2026-12-22", "2026-12-23"]
    assert out[1]["close"] == 2.1
    assert refresh_mc57.fill_row_holes(rows, "SPY", ["2026-12-22"], bars) is None


def _market(rows_by_symbol):
    return {"series": rows_by_symbol, "massive_fallback_symbols": [], "tradingview_fallback_symbols": []}


def test_market_inputs_completes_soxx_iwm_current_bar(monkeypatch, tmp_path: Path):
    sessions = ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]
    full = [{"date": d, "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1} for d in sessions]
    short = full[:-1]
    monkeypatch.setattr(refresh_mc57.la, "download_market_inputs",
                        lambda yf, **kw: _market({"QQQ": list(full), "SPY": list(full), "SOXX": list(short), "IWM": list(short)}))
    monkeypatch.setattr(refresh_mc57.mf, "tradingview_daily_bars",
                        lambda symbols, day: {"SOXX": {"date": day, "open": 2, "high": 2, "low": 2, "close": 2, "volume": 0}})
    bars = lambda days: {"2026-12-23": {"IWM": {"o": 3, "h": 3, "l": 3, "c": 3, "v": 9}}}
    out = refresh_mc57.market_inputs("2026-12-23", "now", sessions=sessions, cache_path=tmp_path / "m.json", etf_bars=bars)
    assert out["series"]["SOXX"][-1] == {"date": "2026-12-23", "open": 2, "high": 2, "low": 2, "close": 2, "volume": 0}
    assert out["series"]["IWM"][-1]["date"] == "2026-12-23" and out["series"]["IWM"][-1]["close"] == 3


def test_market_inputs_leaves_soxx_short_when_no_dated_bar(monkeypatch, tmp_path: Path):
    sessions = ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]
    full = [{"date": d, "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1} for d in sessions]
    monkeypatch.setattr(refresh_mc57.la, "download_market_inputs",
                        lambda yf, **kw: _market({"QQQ": list(full), "SPY": list(full), "SOXX": full[:-1]}))
    monkeypatch.setattr(refresh_mc57.mf, "tradingview_daily_bars", lambda symbols, day: {})
    out = refresh_mc57.market_inputs("2026-12-23", "now", sessions=sessions, cache_path=tmp_path / "m.json", etf_bars=None)
    assert out["series"]["SOXX"][-1]["date"] == "2026-12-22"
