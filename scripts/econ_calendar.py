"""来週の経済指標 (Weekly tab) from the official release calendars (display only).

The frozen generator guessed every date by weekday (jobs report = first Friday, CPI = second Wednesday, FOMC = third
Wednesday).  Against the real dates of 2024-26 it hit 13 of 36 for CPI and 9 of 24 for FOMC, and for 2027-01-01, a
holiday, it announced the jobs report that comes out on 01-08.  Dates now come from seed/econ-calendar.json.
"""
from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path
from typing import Any

SEED = Path("seed/econ-calendar.json")
DAYS = 8  # today and the seven days after it, as before
NAMES = {  # key: (name, importance, category)
    "FOMC": ("FOMC(政策金利)", 3, "金融政策"),
    "NFP": ("雇用統計(NFP)", 3, "雇用・賃金"),
    "CPI": ("CPI", 3, "インフレ"),
    "PCE": ("PCE(個人消費/物価)", 3, "FRB重視インフレ"),
    "PPI": ("PPI", 2, "卸インフレ"),
    "RETAIL": ("小売売上高", 2, "消費"),
    "ISM": ("ISM製造業", 2, "景況感"),
}
WEEK = "月火水木金土日"


def load(root: Path) -> dict[str, Any] | None:
    try:
        cal = json.loads((root / SEED).read_text(encoding="utf-8"))
        return cal if cal.get("years") and cal.get("events") else None
    except (OSError, ValueError):
        return None


def upcoming(cal: dict[str, Any], today: dt.date, days: int = DAYS) -> list[tuple[dt.date, str, int, str]] | None:
    """Events in [today, today + days), or None when a day that can hold one lies outside the calendar's years.

    The last days of the year before the first covered one are fine: those releases are already out.
    """
    end = today + dt.timedelta(days=days)
    years = {int(y) for y in cal["years"]}
    last = end - dt.timedelta(days=1)
    if last.year not in years:
        return None
    if today.year not in years and not (today.month == 12 and today.day >= 24):
        return None
    out = []
    for key, (name, stars, cat) in NAMES.items():
        for d in cal["events"].get(key, []):
            day = dt.date.fromisoformat(d)
            if today <= day < end:
                out.append((day, name, stars, cat))
    for i in range(days):
        day = today + dt.timedelta(days=i)
        if day.weekday() == 3:
            out.append((day, "新規失業保険", 2, "労働(毎週木曜の目安)"))
    return sorted(out, key=lambda e: (e[0], -e[2], e[1]))


def card(events: list[tuple[dt.date, str, int, str]]) -> str:
    """Same markup as the generator's card."""
    rows = "".join(
        f'<div class="ecrow"><span class="ecdate num">{d.month}/{d.day}<span class="ecw">({WEEK[d.weekday()]})</span></span>'
        f'<span class="ecnm">{html.escape(name)}<span class="eccat">{html.escape(cat)}</span></span>'
        f'<span class="ecimp {"neg" if stars >= 3 else "warnc"}">{"★" * stars}</span></div>'
        for d, name, stars, cat in events)
    body = rows or '<div class="empty">来週の主要指標なし（谷間）</div>'
    return ('<div class="card"><h2>来週の経済指標 <span class="h2en">Next Week</span></h2>'
            '<div class="sub">公式の発表日程（FRB・労働省・商務省・ISM、米国の日付）。★=重要度。</div>'
            f'<div class="eccal">{body}</div>'
            '<div class="note" data-fold="0">※日程は変更されることがあるので、直前に公式サイトで確認。'
            '2015〜2026年の検証では、FOMC・CPI・雇用統計の前に新規を控える、TQQQ枠を減らす、で成績がはっきり良くなるものはなかった。'
            '発表を理由に売買ルールは変えない。</div></div>')


def install(module: Any, root: Path) -> None:
    """Swap the generator's guess for the official dates; keep the guess for years without data."""
    original = getattr(module, "build_econ_calendar", None)
    cal = load(root)
    if original is None or cal is None:
        return

    def build(asof=None):
        try:
            import pandas as pd
            events = upcoming(cal, pd.Timestamp(asof).date() if asof else dt.date.today())
        except Exception as exc:  # display only
            print(f"econ calendar skipped: {exc!r}", flush=True)
            events = None
        if events is None:
            print("::warning title=econ calendar::no official dates for this week; showing the estimate", flush=True)
            return original(asof)
        return card(events)

    module.build_econ_calendar = build
