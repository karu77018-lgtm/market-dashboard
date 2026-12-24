"""青の地図 tab: the same states as the swing rule, drafts without Positions names, idempotent insertion."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import blue_map as bm  # noqa: E402
import index_color as ic  # noqa: E402
import post_cards  # noqa: E402

PAGE = ('<html><head></head><body><nav><a class="tabx" href="#t-themes" onclick="x">Themes</a><a class="tabx" href="#t-movers">Movers</a></nav>'
        '<section id="t-alloc"></section><section id="t-themes"></section><footer class=\'disc\'>f</footer></body></html>')


def frame(session="2026-12-18", days=700):
    idx = pd.bdate_range(end=session, periods=days)
    rows = []
    rng = np.random.default_rng(7)
    for k in range(24):
        drift = .002 if k < 12 else -.001            # twelve steady climbers, twelve decliners
        c = 60 * np.exp(np.cumsum(drift + rng.normal(0, .004, days)))
        rows.append(pd.DataFrame({"ticker": f"T{k:02d}", "date": idx, "open": c, "high": c * 1.004, "low": c * .996, "close": c, "volume": 5e6}))
    rows.append(pd.DataFrame({"ticker": "THIN", "date": idx, "open": 50., "high": 51., "low": 49., "close": 50., "volume": 100.}))
    return pd.concat(rows, ignore_index=True)


DET = {f"T{k:02d}": {"sec": "1. 強い分野" if k < 12 else "2. 弱い分野", "sth": "上がる" if k < 12 else "下がる"} for k in range(24)} | {"THIN": {"sec": "1. 強い分野", "sth": "上がる"}}


def test_climbers_are_blue_decliners_red_and_thin_names_are_not_counted():
    st = bm.compute(frame(), DET, "2026-12-18")
    assert st["n"][0] == 24 and st["count"]["1"][0] >= 10 and st["count"]["3"][0] >= 10
    assert [r["g"] for r in st["sth"]] == ["上がる", "下がる"] and st["sth"][1]["b"] == 0
    assert len(st["days"]) == len(st["share"]) == bm.DAYS and "THIN" not in {s["t"] for s in st["stocks"]}


def test_state_matches_the_swing_screeners_own_weekly_sar_and_ema():
    from breakout_health import _sar_up_at
    f = frame()
    st, w = bm.states(f, list(DET), 30)
    wide = {k: f.pivot(index="date", columns="ticker", values=k) for k in ("high", "low", "close")}
    el = wide["low"].ewm(span=21, adjust=False).mean()
    cache = {}
    for t in ("T00", "T05", "T15"):
        for d in st.index:
            up = _sar_up_at(cache, t, wide["high"], wide["low"], wide["close"], d)
            assert (st.at[d, t] in (1, 2)) <= up
            if st.at[d, t] == 1:
                assert wide["close"].at[d, t] >= el.at[d, t]


def test_a_missing_session_keeps_the_stored_tab():
    assert bm.compute(frame(), DET, "2026-12-21") is None


def test_tab_is_inserted_once_after_themes_and_redraws_from_its_own_state(tmp_path):
    st = bm.compute(frame(), DET, "2026-12-18")
    st["gate"] = "1" * len(st["days"])
    once = bm.apply(PAGE, tmp_path, st)
    twice = bm.apply(once, tmp_path)
    assert once == twice and once.count(f'href="#{bm.TAB_ID}"') == 1
    at = [once.index(f'href="#{x}"') for x in ("t-themes", "t-blue", "t-movers")]
    assert at == sorted(at)
    assert bm.embedded_state(once)["count"] == st["count"]


def test_gate_line_uses_the_long_index_history(tmp_path, monkeypatch):
    monkeypatch.setattr(post_cards, "five_years", lambda s, r: (["2026-01-02", "2026-01-05"], [1, 2], [True, False]))
    assert bm.gate_line(["2026-01-01", "2026-01-02", "2026-01-05"], tmp_path) == "-10"


def test_drafts_lead_with_the_finding_and_never_name_positions_stocks():
    st = json.loads((ROOT / bm.SEED).read_text(encoding="utf-8"))
    f = bm.facts(st, ROOT)
    every = {s["t"] for s in st["stocks"]}
    x, note = bm.drafts(st, f, every)
    assert "$" not in x + note                                  # everything held back -> no examples at all
    x, note = bm.drafts(st, f, set())
    assert x.startswith(bm.headline(st, f)) and note.startswith("【")
    assert not re.search(r"\S\$[A-Z]", x + note)                # a space before every cashtag
    doc = bm.card_doc(st, f)
    assert "MC57" not in doc and "21EMA" not in doc and "SAR" not in doc and "本命" not in doc


def _bars(closes):
    d = pd.bdate_range(end="2026-12-18", periods=len(closes))
    return [[str(x.date()), c * 1.005, c * .995, c] for x, c in zip(d, closes)]


def test_index_colours_tell_a_pullback_from_a_long_decline():
    up = [100 * 1.002 ** i for i in range(400)]
    dip = up + [up[-1] * .994 ** i for i in range(1, 16)]             # a dip that stays over the 200-day line
    fall = up + [up[-1] * .994 ** i for i in range(1, 90)]            # ... and one that breaks it
    col = lambda c: ic.colors([x * 1.005 for x in c], [x * .995 for x in c], c)[-1]  # noqa: E731
    assert col(up) == (1, True) and col(dip) == (3, False) and col(fall) == (3, True)


def test_index_bars_grow_by_the_new_session_and_follow_a_split(tmp_path):
    b = _bars([100.0 + i * .1 for i in range(300)])
    rows = [{"date": b[-1][0], "high": b[-1][1], "low": b[-1][2], "close": b[-1][3]}, {"date": "2026-12-21", "high": 131., "low": 129., "close": 130.}]
    out = ic.extend(b, rows, "2026-12-21")
    assert len(out) == 301 and out[-1] == ["2026-12-21", 131.0, 129.0, 130.0] and ic.extend(out, rows, "2026-12-21") == out
    half = [{**r, **{k: r[k] / 2 for k in ("high", "low", "close")}} for r in rows]
    assert abs(ic.extend(b, half, "2026-12-21")[0][3] - b[0][3] / 2) < .01
    paid = [{**rows[0], **{k: rows[0][k] * .998 for k in ("high", "low", "close")}}, rows[1]]          # a dividend: earlier prices shrink a little
    got = ic.extend(b, paid, "2026-12-21")
    assert abs(got[0][3] / b[0][3] - .998) < 1e-6 and got[-1][3] == 130.0
    assert ic.extend(b, [{"date": "2027-01-05", "high": 1., "low": 1., "close": 1.}], "2027-01-05") == []     # a hole: no guess


def test_index_card_is_drawn_from_the_state_and_absent_without_it():
    row = {"s": "QQQ", "lev": "TQQQ", "c": 3, "d": False, "n": 4, "gap": -1.4, "h": "31" * 100 + "30" * 152}
    card = bm.idx_card({"idx": [row]})
    assert "薄い赤" in card and "長期上昇の中の押し" in card and bm.PALE[3] in card and bm.COL[3] in card and "+1.4%" in card
    assert bm.idx_card({}) == ""


def test_index_card_and_positions_read_the_same_200_day_line():
    bars = ic.load(ROOT)["QQQ"]
    c = [x[3] for x in bars]
    row = next(r for r in ic.compute(ROOT, bars[-1][0]) if r["s"] == "QQQ")
    assert row["gap"] == round((c[-1] / (sum(c[-200:]) / 200) - 1) * 100, 1)


def test_index_row_survives_a_same_session_rerun_without_its_current_bar(tmp_path):
    b = _bars([100.0 + i * .1 for i in range(300)])
    session = b[-1][0]
    (tmp_path / "seed").mkdir()
    (tmp_path / ic.SEED).write_text(json.dumps({"bars": {"SOXX": b}}), encoding="utf-8")
    stale = [{"date": x[0], "high": x[1], "low": x[2], "close": x[3]} for x in b[-30:-1]]   # stops one session early
    out = ic.compute(tmp_path, session, {"series": {"SOXX": stale}})
    assert [r["s"] for r in out] == ["SOXX"]
    assert json.loads((tmp_path / ic.SEED).read_text())["bars"]["SOXX"][-1][0] == session


def test_index_row_still_absent_when_no_run_has_the_session(tmp_path):
    b = _bars([100.0 + i * .1 for i in range(300)])
    (tmp_path / "seed").mkdir()
    (tmp_path / ic.SEED).write_text(json.dumps({"bars": {"SOXX": b[:-1]}}), encoding="utf-8")
    stale = [{"date": x[0], "high": x[1], "low": x[2], "close": x[3]} for x in b[-30:-1]]
    assert ic.compute(tmp_path, b[-1][0], {"series": {"SOXX": stale}}) == []
