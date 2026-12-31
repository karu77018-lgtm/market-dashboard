"""2026-12-31: the Weekly tab announced the jobs report for 2027-01-01 (a holiday); the real date is 01-08."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import econ_calendar as ec  # noqa: E402

CAL = ec.load(ROOT)


def names(day):
    return [(d.isoformat(), n) for d, n, _, _ in ec.upcoming(CAL, dt.date.fromisoformat(day))]


def test_new_year_week_has_no_jobs_report_on_the_holiday():
    got = names("2026-12-30")
    assert ("2027-01-05", "ISM製造業") in got
    assert not any(d == "2027-01-01" for d, _ in got) and not any("雇用統計" in n for _, n in got)
    assert ("2027-01-08", "雇用統計(NFP)") in names("2027-01-04")


def test_official_dates_replace_the_weekday_guess():
    assert ("2027-01-27", "FOMC(政策金利)") in names("2027-01-22") and not any("FOMC" in n for _, n in names("2027-01-15"))
    assert ("2027-02-11", "CPI") in names("2027-02-08")
    assert not any("FOMC" in n for _, n in names("2027-10-22"))      # 26-27 October 2027: strategy meeting, no decision


def test_calendar_is_complete_and_on_weekdays():
    from market_calendar import is_trading_day
    for key, days in CAL["events"].items():
        assert key in ec.NAMES and days == sorted(set(days))
        assert len(days) == (7 if key == "FOMC" else 12)
        assert all(dt.date.fromisoformat(d).weekday() < 5 and int(d[:4]) in CAL["years"] for d in days)
        assert key in ("NFP",) or all(is_trading_day(dt.date.fromisoformat(d)) for d in days)


def test_years_without_dates_keep_the_estimate(capsys):
    assert ec.upcoming(CAL, dt.date(2027, 12, 28)) is None and ec.upcoming(CAL, dt.date(2026, 11, 2)) is None
    module = SimpleNamespace(build_econ_calendar=lambda asof=None: "estimate")
    ec.install(module, ROOT)
    assert module.build_econ_calendar(asof="2027-12-28") == "estimate" and "::warning" in capsys.readouterr().out
    page = module.build_econ_calendar(asof="2027-01-08")
    assert "雇用統計(NFP)" in page and "1/13" in page and "公式の発表日程" in page


def test_missing_file_leaves_the_generator_alone(tmp_path):
    module = SimpleNamespace(build_econ_calendar="original")
    ec.install(module, tmp_path)
    assert module.build_econ_calendar == "original"
    (tmp_path / "seed").mkdir()
    (tmp_path / "seed/econ-calendar.json").write_text(json.dumps({"years": []}), encoding="utf-8")
    assert ec.load(tmp_path) is None
