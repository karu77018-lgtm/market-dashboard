"""Exchange list for the TradingView links."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tv_links as tv  # noqa: E402


def test_group_keeps_site_names_and_traded_funds():
    rows = [("AAA", "NASDAQ", "stock", 1), ("ZZZ", "NYSE", "stock", 9e9), ("XLK", "AMEX", "fund", 1e6), ("TINY", "AMEX", "fund", 10), ("OTC", "OTC", "stock", 1)]
    assert tv.group(rows, {"AAA", "OTC"}) == {"NASDAQ": ["AAA"], "AMEX": ["XLK"]}


def test_short_scan_keeps_the_stored_file(tmp_path, monkeypatch):
    (tmp_path / "chart-data").mkdir()
    (tmp_path / "chart-data" / "index.json").write_text(json.dumps({"ticker_to_shard": {"AAA": 0, "BBB": 0}}))
    (tmp_path / tv.FILE).write_text("old")
    monkeypatch.setattr(tv, "fetch", lambda: [("AAA", "NYSE", "stock", 1)])
    tv.write(tmp_path)
    assert (tmp_path / tv.FILE).read_text() == "old"
    monkeypatch.setattr(tv, "fetch", lambda: [("AAA", "NYSE", "stock", 1), ("BBB", "NASDAQ", "stock", 1)])
    tv.write(tmp_path)
    assert json.loads((tmp_path / tv.FILE).read_text()) == {"NASDAQ": ["BBB"], "NYSE": ["AAA"]}
