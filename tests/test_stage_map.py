"""ステージ tab: same stage as the stock pop-up, holiday weeks, list membership guards, idempotent insertion."""
import io
import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stage_map as sm  # noqa: E402

PAGE = ('<html><head></head><body><nav><a class="tabx" href="#t-themes" onclick="x">Themes</a><a class="tabx" href="#t-movers">Movers</a></nav>'
        "<section id=\"t-themes\"></section><footer class='disc'>f</footer></body></html>")


def frame(session="2026-12-18", days=520):
    idx = pd.bdate_range(end=session, periods=days)
    x = np.arange(days)
    shape = {"UP": 50 * np.exp(.002 * x), "DOWN": 90 * np.exp(-.002 * x),
             "BASE": np.where(x < days - 5, 90 * np.exp(-.002 * x), 90 * np.exp(-.002 * days) * 1.5),
             "TOP": np.where(x < days - 5, 50 * np.exp(.002 * x), 50 * np.exp(.002 * days) * .7)}
    rows = [pd.DataFrame({"ticker": t, "date": idx, "close": c, "volume": 5e6}) for t, c in shape.items()]
    rows.append(pd.DataFrame({"ticker": "YOUNG", "date": idx[-60:], "close": 40., "volume": 5e6}))
    rows.append(pd.DataFrame({"ticker": "THIN", "date": idx, "close": shape["UP"], "volume": 10.}))
    return pd.concat(rows, ignore_index=True)


LISTS = {"ndx": ["UP", "DOWN", "YOUNG", "GONE"], "spx": ["TOP", "BASE"], "watch": ["THIN"]}


def test_the_four_stages_and_short_history():
    st, weekly = sm.compute(frame(), "2026-12-18", LISTS, {"UP": "強い"})
    got = {t: (r[0] if r else 0) for t, r in zip(st["t"], st["a"])}
    assert got == {"UP": 2, "DOWN": 4, "BASE": 1, "TOP": 3, "YOUNG": 0, "THIN": 2}
    assert st["miss"]["ndx"] == ["GONE"] and "THIN" not in {st["t"][i] for i in st["lists"]["all"]}
    base = st["a"][st["t"].index("BASE")]
    assert base[1] == 1 and base[2] == 4                      # first week, came from 下落
    assert len(weekly["d"]) == len(weekly["c"]["UP"]) and st["hist"]["ndx"][-1] == [0, 1, 0, 1]


def test_running_week_is_separate_and_a_holiday_week_closes_on_thursday():
    mid, _ = sm.compute(frame("2026-12-23"), "2026-12-23", LISTS, {})
    assert mid["week"] == "2026-12-18" and mid["run"] == "2026-12-23" and mid["b"]
    thu, _ = sm.compute(frame("2026-12-24"), "2026-12-24", LISTS, {})
    assert thu["week"] == "2026-12-24" and thu["run"] is None and thu["b"] is None
    assert sm.compute(frame(), "2026-12-21", LISTS, {}) is None


def test_popup_stage_uses_the_same_week_end_only_inside_weinstein_stage():
    from build_exact_source_mc57_clone import _install_stage_week_patch
    m = types.SimpleNamespace()
    m._drop_unconfirmed_week = lambda w, ts: w[:-1] if pd.Timestamp(ts).weekday() < 4 else w
    m.weinstein_stage = lambda c: m._drop_unconfirmed_week([1, 2, 3], c)
    keep = m._drop_unconfirmed_week
    _install_stage_week_patch(m)
    assert m.weinstein_stage("2026-12-24") == [1, 2, 3] and m.weinstein_stage("2026-12-23") == [1, 2]
    assert m._drop_unconfirmed_week is keep


def test_an_implausible_membership_is_dropped_and_goog_is_one_line(monkeypatch):
    names = ["GOOG", "GOOGL"] + [f"N{i}" for i in range(99)]
    def fake(req, timeout=0):
        n = names if b"NDX" in req.data else ["A", "B"]
        return io.BytesIO(json.dumps({"data": [{"d": [x]} for x in n]}).encode())
    monkeypatch.setattr(sm.urllib.request, "urlopen", fake)
    got = sm.fetch_members()
    assert set(got) == {"ndx"} and "GOOG" not in got["ndx"] and len(got["ndx"]) == 100


def test_tab_is_inserted_once_and_redraws_from_its_own_state(tmp_path):
    st, _ = sm.compute(frame(), "2026-12-18", LISTS, {})
    once = sm.apply(PAGE, tmp_path, st)
    assert once == sm.apply(once, tmp_path) and once.count(f'href="#{sm.TAB_ID}"') == 1
    assert once.index('href="#t-themes"') < once.index(f'href="#{sm.TAB_ID}"') < once.index('href="#t-movers"')
    assert sm.embedded_state(once) == json.loads(json.dumps(st))
    assert sm.apply(PAGE, tmp_path) == PAGE                    # nothing stored: page untouched
