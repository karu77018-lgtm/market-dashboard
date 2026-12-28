"""RS線の更新: update days, groups, the frozen reopening lists and the section inside the 青の地図 tab."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import blue_map as bm  # noqa: E402
import rsline_map as rm  # noqa: E402

SESSION, DAYS = "2026-12-18", 600
IDX = pd.bdate_range(end=SESSION, periods=DAYS)
SPY = pd.Series(100 * 1.0004 ** np.arange(DAYS), index=IDX)
DET = {f"T{k:02d}": {"sec": "1. 強い分野" if k < 12 else "2. 弱い分野", "sth": "上がる" if k < 12 else "下がる"} for k in range(24)}


def frame(stop: int = 0):
    """T00-T11 beat SPY every day (T00 stopped doing so ``stop`` sessions ago), T12-T23 lag it."""
    rows = []
    for k in range(24):
        r = np.full(DAYS, .002 + k * 1e-5 if k < 12 else -.0005)
        if k == 0 and stop:
            r[-stop:] = -.001
        c = 60 * np.exp(np.cumsum(r))
        rows.append(pd.DataFrame({"ticker": f"T{k:02d}", "date": IDX, "open": c, "high": c, "low": c, "close": c, "volume": 5e6}))
    return pd.concat(rows, ignore_index=True)


def days_gate(off=20, on=0):
    d = [str(x.date()) for x in IDX[-252:]]
    return d, "1" * (252 - off - on) + "0" * off + "1" * on


def test_updates_today_and_within_five_sessions_and_by_theme():
    st, _ = rm.compute(frame(stop=3), DET, SPY, SESSION, *days_gate())
    assert st["n"] == 24 and st["today"] == 11 and len(st["stocks"]) == 12
    assert {r["t"]: r["b"] for r in st["stocks"]}["T00"] == 3
    a = st["sec"][0]
    assert a["g"] == "強い分野" and a["u"] == [12, 12, 12, 11] and a["sub"][0]["g"] == "上がる"
    assert st["sec"][1]["u"] == [0, 0, 0, 0] and all(len(r["rs"]) == 3 for r in st["stocks"])


def test_kept_list_only_while_the_gate_is_off():
    assert rm.compute(frame(), DET, SPY, SESSION, *days_gate())[0]["on"] is False
    st = rm.compute(frame(), DET, SPY, SESSION, *days_gate(0))[0]
    assert st["on"] is True and st["kept"] == []


def test_no_state_when_an_input_misses_the_session():
    assert rm.compute(frame(), DET, SPY.iloc[:-1], SESSION, *days_gate())[0] is None
    assert rm.compute(frame(), DET, SPY, "2026-12-21", *days_gate())[0] is None


def test_a_reopening_is_frozen_once_and_followed_later():
    d, g = days_gate(20, 1)
    assert rm.reopenings(d, g) == [SESSION] and rm.reopenings(*days_gate(5, 1)) == []
    p = rm.panel(frame(), SPY)
    led = rm.follow({"events": {}}, p, d, g)
    first = json.dumps(led)
    assert led["events"][SESSION]["kept"] and json.dumps(rm.follow(led, p, d, g)) == first
    old = str(IDX[-41].date())
    ev = {"kept": ["T01"], "none": [], "all": ["T01", "T12"], "ret": {}}
    out = rm.follow({"events": {old: ev}}, p, d, "1" * 252)["events"][old]["ret"]
    assert set(out) == {"20"} and out["20"]["kept"] > out["20"]["all"] and out["20"]["none"] is None


def test_section_sits_at_the_top_of_the_rs_tab_once(tmp_path):
    page = '<html><head></head><body><section id="t-rs"><div class="card">RANK</div></section><section id="t-x"></section></body></html>'
    st = rm.compute(frame(), DET, SPY, SESSION, *days_gate())[0]
    once = rm.apply(page, tmp_path, st)
    assert rm.apply(once, tmp_path) == once and once.count('id="rm-new"') == 1
    assert once.index("① RS線の更新") < once.index('id="rm-new"') < once.index("② RSの順位") < once.index("RANK") < once.index('id="t-x"')
    assert "#t-blue" not in once and "<u>%</u><small>12銘柄</small>" in once
    assert rm.embedded_state(once)["session"] == SESSION
    assert rm.apply(page, tmp_path) == page


def test_overlap_marks_come_from_the_sites_own_lists():
    page = ('<div id="mc57-swing-screener"><div class="sw-sec"><span>本命<small>x</small></span></div><div class="sw-empty">なし</div>'
            '<div class="sw-sec"><span>次の候補<small>x</small></span><button class="cp" data-tk="AAA,BBB"></button></div></div>'
            '<div class="card" id="rsline-lead"><div class="hdr"><h2>RSライン先行</h2><button class="cp" data-tk="CCC"></button></div></div>')
    assert rm.marks(page) == {"CCC": "RS先行", "AAA": "次の候補", "BBB": "次の候補"}


def test_balance_and_gate_age():
    lab = {f"T{k:02d}": "Technology" if k < 12 else "Utilities" for k in range(24)}
    import pytest
    with pytest.MonkeyPatch.context() as m:
        m.setattr(rm, "MIN_SEC", 5)
        st = rm.compute(frame(), DET, SPY, SESSION, *days_gate(), lab)[0]
    assert st["bal"][-1] == 100 and len(st["bal"]) == len(st["days"])
    assert [rm.side(x) for x in (-.1, 0, 3.8, 3.9)] == ["守り優勢", "中間", "中間", "攻め優勢"]
    assert rm.gate_age(*days_gate(20)) == (False, 20, False) and rm.gate_age(*days_gate(20, 3)) == (True, 3, False)
    assert rm.gate_age(["a", "b"], "11") == (True, 2, True) and rm.gate_age(["a"], "-") is None
    card = rm.climate(st, bm)
    assert "停止中" in card and "攻め優勢" in card and card.count("class=now") == 1
    st.pop("bal")
    assert "停止から20日以内" in rm.climate(st, bm) and "攻め−守り<small>" not in rm.climate(st, bm)


def test_every_name_of_a_theme_is_reachable_by_the_age_of_its_update():
    det = {t: dict(v, sth="小さい" if t in ("T10", "T11") else v["sth"]) for t, v in DET.items()}
    st = rm.compute(frame(stop=3), det, SPY, SESSION, *days_gate())[0]
    a = st["sec"][0]
    assert [s["g"] for s in a["sub"]] == ["上がる", rm.SMALL] and sum(len(s["m"]) for s in a["sub"]) == a["n"] == 12
    assert {t: k for t, k, _ in a["sub"][0]["m"]}["T00"] == 3 and a["sub"][0]["m"][0][1] == 0
    assert all(k is None for s in st["sec"][1]["sub"] for _, k, _ in s["m"])
    out = rm.flow(st, bm.tint)
    assert out.count('class="rm-n"') == 24 and "60日更新なし" in out and "5日以内<small>1銘柄" in out


def test_chart_file_and_the_reference_chip_on_positions():
    f = frame(stop=3)
    p = rm.panel(f, SPY)
    d = rm.chart_data(f, p, SPY, SESSION, *days_gate())
    assert len(d["dates"]) == len(d["spy"]) == len(d["gate"]) == 260 and d["dates"][-1] == SESSION and d["gate"][-1] == "0"
    assert d["t"]["T01"]["m"][-1] == 259 and d["t"]["T00"]["m"][-1] == 256 and d["t"]["T20"]["m"] == []
    assert set(d["t"]["T01"]["b"]) <= set("-1234") and len(d["t"]["T01"]["b"]) == 260
    last = f[(f.ticker == "T00") & (f.date == IDX[-1])].close.iloc[0] / SPY.iloc[-1]
    assert abs(last / d["t"]["T00"]["x"] - 1 - p["gap"]["T00"].iloc[-1]) < 1e-4
    chip = '<span class="sw-c">RS21 9・63 9</span>'
    page = (f'<div id="mc57-swing-screener"><div class="sw-t" data-tkone="AAA">{chip}</div><div class="sw-t nx" data-tkone="BBB">{chip}</div></div></section>'
            f'<div class="sw-t" data-tkone="AAA">{chip}</div>')
    out = rm.chip_positions(page, {"AAA": -1.5})
    assert out.count("RS線 高値まで1.5%") == 1 and rm.chip_positions(out, {"AAA": -1.5}) == out
    assert rm.chip_positions(out, {}) == page
