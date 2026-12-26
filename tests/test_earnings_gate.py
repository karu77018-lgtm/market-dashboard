"""決算まで7日以内なら新規で買わない（2026-12-28の判定から）"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import earnings_gate as eg  # noqa: E402
import rules_tab  # noqa: E402
import swing_screener as ss  # noqa: E402
import track_record as tr  # noqa: E402

ts = lambda text: datetime.fromisoformat(text).replace(tzinfo=eg.NY).timestamp()
row = lambda nxt, nflag, last="2026-10-20T16:05", lflag=1: ["AAA", nxt and ts(nxt), nflag, last and ts(last), lflag]


@pytest.mark.parametrize("session,nxt,flag,n", [
    ("2026-12-28", "2027-01-07T16:05", 1, 8),    # after the close: 1/8 trades on it (1/1 is a holiday)
    ("2026-12-28", "2027-01-07T08:00", -1, 7),
    ("2026-12-28", "2026-12-28T16:05", 1, 1),    # reports tonight: the next open already trades on it
    ("2026-12-31", "2027-01-04T07:00", -1, 1),
    ("2026-12-28", "2027-01-07T07:00", 0, 8),    # no time given: the last report was after the close
])
def test_sessions_to_the_reaction(session, nxt, flag, n):
    x = eg.from_tv(row(nxt, flag), session)
    assert eg.sessions_until(session, eg.date.fromisoformat(x["r"])) == n and x["sure"] is (flag != 0)


def test_report_published_tonight_is_found_after_the_date_rolled():
    x = eg.from_tv(row("2027-03-30T08:00", 0, "2026-12-28T16:05", 1), "2026-12-28")
    assert x["r"] == "2026-12-29" and x["sure"]


def test_unconfirmed_date_takes_the_earlier_source_only_for_buys():
    tv = lambda names: {t: row("2027-02-17T07:00", 0) for t in names}
    ya = lambda t, s: {"r": "2027-01-05", "d": "2027-01-04", "sure": False}
    got = eg.fetch(["AAA", "BBB"], "2026-12-28", {"AAA"}, scan=tv, yahoo=ya)
    assert got["AAA"]["r"] == "2027-01-05" and got["BBB"]["r"] == "2027-02-18"
    sure = lambda names: {t: row("2027-02-17T07:00", -1) for t in names}
    assert eg.fetch(["AAA"], "2026-12-28", {"AAA"}, scan=sure, yahoo=ya)["AAA"]["r"] == "2027-02-17"


def test_failures_leave_the_date_unknown_and_do_not_block():
    def boom(*a):
        raise OSError("down")
    got = eg.fetch(["AAA"], "2026-12-28", {"AAA"}, scan=boom, yahoo=boom)
    r = {"ticker": "AAA", "sar_up": True}
    eg.mark([r], got, "2026-12-28")
    assert got == {} and ss.buyable(r) and "不明" in eg.chip(r, True) and eg.chip(r) == ""


@pytest.mark.parametrize("session,r_day,ok", [("2026-12-28", "2027-01-07", False), ("2026-12-28", "2027-01-08", True),
                                              ("2026-12-24", "2026-12-28", True)])
def test_cutover_and_threshold(session, r_day, ok):
    r = {"ticker": "AAA", "sar_up": True}
    eg.mark([r], {"AAA": {"r": r_day, "d": r_day, "sure": True}}, session)
    assert ss.buyable(r) is ok


def _core(t):
    return {"ticker": t, "close": 100.0, "chg": 0.01, "prev_chg": 0.0, "rs189": 95, "rs21": 90, "rs63": 90, "pivot_line": 98.0,
            "hl": 90.0, "inside": False, "pos": None, "streak": 3, "dv": 97, "vc": 0.8, "vdry": 0.7, "ext10": 0.01, "el21": 95.0,
            "udvr": 1.0, "above_low": 1.5, "stop": 92.0, "add": 110.0, "add2": 120.0, "sar_up": True, "sar_age": 4}


def test_card_and_record_move_it_to_the_not_bought_list():
    rows = [_core("NEAR"), _core("FARR")]
    eg.mark(rows, {"NEAR": {"r": "2027-01-05", "d": "2027-01-04", "sure": True},
                   "FARR": {"r": "2027-02-18", "d": "2027-02-17", "sure": False}}, "2026-12-28")
    card = ss.card_html({"session": "2026-12-28", "core": rows, "late": [], "watch": [], "ep": [], "universe": 2, "selected": 2,
                         "regime": {"on": True, "close": 700.0, "ma": 600.0, "dist": -0.05, "date": "2026-12-28"}})
    page = '<section id="t-alloc">' + card + "</section>"
    assert tr.published_best(page) == ("ok", ["FARR"])
    b = tr.published_blocked(page)
    assert [x["t"] for x in b] == ["NEAR"] and b[0]["why"] == ["決算が近い"] and not b[0]["regime_only"]
    assert "決算まで5日（1/4）" in card and "決算まで35日（2/17ごろ・日付は未確定）" in card


def test_rules_tab_states_it():
    h = rules_tab.rules_html()
    for x in ("決算まで7日以内なら、全条件OKでも買わない", "避けても避けなくても39.4%", "決算まで7日以内の銘柄を新規で買わない"):
        assert x in h
