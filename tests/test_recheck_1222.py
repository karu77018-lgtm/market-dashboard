"""2026-12-22 fixes: stuck prices, split guard, breakout health with few signals, labels, 高値圏の目印."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import audit_display as ad  # noqa: E402
import breakout_health as bh  # noqa: E402
import build_exact_source_mc57_clone as clone  # noqa: E402
import high_zone as hz  # noqa: E402
import regime_history as rh  # noqa: E402
from test_review_fixes_1013 import _frozen_source  # noqa: E402


def _wide(**cols):
    idx = pd.bdate_range("2026-12-17", periods=3)
    return {k: pd.DataFrame(v, index=idx, dtype=float) for k, v in cols.items()}


def test_open_outside_the_range_no_longer_loses_the_day():
    w = _wide(Open={"A": [10, 10, 9.5], "B": [10, 10, 10.6], "C": [10, 10, 10], "D": [10, 10, 10]},
              High={"A": [11, 11, 11], "B": [10.5, 10.5, 10.5], "C": [11, 11, 11], "D": [11, 11, 9]},
              Low={"A": [9, 9, 10], "B": [9, 9, 9], "C": [9, 9, 9], "D": [9, 9, 10]},
              Close={"A": [10, 10, 10.8], "B": [10, 10, 9.2], "C": [10, 10, 11.1], "D": [10, 10, 9.5]},
              Volume={k: [1, 1, 1] for k in "ABCD"})
    close = w["Close"].copy()
    assert clone.repair_price_envelope(w) == 3
    pd.testing.assert_frame_equal(w["Close"], close)                       # closes are never touched
    assert w["Open"]["A"].iloc[-1] == 10 and w["Open"]["B"].iloc[-1] == 10.5
    assert w["High"]["C"].iloc[-1] == 11.1                                  # a close just outside widens the range
    assert w["High"]["D"].iloc[-1] == 9                                     # a crossed range stays for the guard
    # the generator's own guard now keeps A, B and C and still rejects D
    ns = _patched_namespace()
    w = {k: pd.concat([v] * 60).set_axis(pd.bdate_range("2026-01-01", periods=180)) for k, v in w.items()}
    clean, _ = ns["_sanitize_price_body"](w)
    assert clean["Close"][["A", "B", "C"]].iloc[-1].round(2).tolist() == [10.8, 9.2, 11.1]
    assert clean["Close"]["D"].iloc[-1] == 10


def test_far_close_is_left_to_the_guard():
    w = _wide(Open={"A": [10, 10, 10]}, High={"A": [11, 11, 11]}, Low={"A": [9, 9, 9]}, Close={"A": [10, 10, 14]},
              Volume={"A": [1, 1, 1]})
    assert clone.repair_price_envelope(w) == 0 and w["High"]["A"].iloc[-1] == 11


def _patched_namespace():
    text = clone.patch_split_guard(_frozen_source())
    compile(text, "patched-source", "exec")
    a = text.index("def _guard_moves(")
    b = text.index("def _validate_price_body(")
    ns = {"np": np, "pd": pd, "MIN_HISTORY_BARS": 20, "SANITIZE_FFILL_LIMIT": 3}
    exec(text[a:b], ns)
    return ns


@pytest.mark.parametrize("guard", ["generator", "history"])
def test_split_guard_keeps_news_and_drops_unadjusted_splits(guard):
    n = 80
    idx = pd.bdate_range("2026-01-01", periods=n)
    price = pd.DataFrame({"NEWS": [10.0] * 60 + [27.0] * 20, "SPLIT": [1.0] * 60 + [25.0] * 20}, index=idx)
    vol = pd.DataFrame({"NEWS": [1e6] * 60 + [6e7] + [5e6] * 19, "SPLIT": [1e7] * 60 + [1.2e6] + [4e5] * 19}, index=idx)
    fn = _patched_namespace()["_guard_moves"] if guard == "generator" else rh.guard_moves
    top = fn(price, vol).abs().max()
    assert top["NEWS"] < 1.5 < top["SPLIT"]
    if guard == "generator":                                             # the per-ticker path uses Series
        assert fn(price["NEWS"], vol["NEWS"]).abs().max() < 1.5 < fn(price["SPLIT"], vol["SPLIT"]).abs().max()


def _health(on, value, held):
    return {"session": "2026-12-22", "value": value, "n": 3, "on": on, "held": held, "since": "2026-12-21",
            "history": [("2026-12-21", -0.05, 6), ("2026-12-22", value, 3)], "chart": []}


def test_few_signals_keep_the_last_state():
    held = _health(False, None, True)
    assert bh.allocation(held, {"on": False}, full=False) == (100, "不調")
    assert bh.allocation(_health(True, None, True), {"on": True}, full=False)[0] == 0
    card = bh.daily_card(held, {"on": False})
    assert "直前の判定（不調）を続け" in card and "<b class=\"big\">100%</b>" in card and "2営業日" in card
    assert "+1.5%を超えると好調に戻る" in bh.positions_line(held, {"on": False})
    assert "0%をまたぐ" not in bh.positions_line(_health(False, -0.06, False), {"on": False})


def test_judge_holds_the_state_when_signals_run_out():
    h = lambda *vals: [(f"2026-12-{i + 1:02d}", v, 0 if v is None else 6) for i, v in enumerate(vals)]
    assert bh.judge(h(None, 0.02, -0.03, 0.01, None, None)) == (False, True, "2026-12-03")
    assert bh.judge(h(0.02, None, 0.03)) == (True, False, "2026-12-01")
    assert bh.judge(h(-0.02, None, 0.02)) == (True, False, "2026-12-03")
    assert bh.judge(h(None, None)) == (None, False, None)


def test_reversal_board_prints_rs189():
    page = ('<h2>転換初動リーダーボード</h2><span class="chip tl-wait" data-tkone="TEAM">TEAM <span class="mut" '
            'style="font-size:10px">RS189 8・・待ち</span></span><span class="chip" data-tkone="NEWCO">NEWCO '
            '<span class="mut" style="font-size:10px">RS189 未取得・◎奪回</span></span><h2>次</h2>'
            '<span data-tkone="TEAM">TEAM <span class="mut">RS189 8・</span></span>'
            '<script>window.DET={"TEAM":{"rs":8.0,"rs189":91.0},"NEWCO":{"rs189":null}};</script>')
    out = ad.fix_reversal_rs(page)
    assert "RS189 91・・待ち" in out and "RS189 —・◎奪回" in out
    assert out.count("RS189 8・") == 1 and ad.fix_reversal_rs(out) == out     # only this card, and once


def test_changelog_reports_the_tqqq_rule():
    t = {"days": {"2026-12-18": {"target": 0.0, "md_switch": True, "full": False},
                  "2026-12-21": {"target": 0.25, "md_switch": False, "full": False}}}
    led = {"sessions": {"2026-12-18": {"best": [], "regime": "off", "qqq_pct": 100},
                        "2026-12-21": {"best": [], "regime": "off", "qqq_pct": 0}}}
    card = ad.changelog_html(led, None, "2026-12-21", t)
    assert "0%→25%" in card and "緊急モード <b>終了" in card and "100%→0%" in card
    assert "重要な変化なし" in ad.changelog_html(led | {"sessions": {k: v | {"qqq_pct": 100} for k, v in led["sessions"].items()}},
                                          None, "2026-12-21", None)


def test_macro_verdict_names_the_pressures():
    base = ('<div class="mbread">マクロの土台は<b class="pos">追い風</b>。総じて、株を後押しするマクロ環境。</div>'
            '<h2>金利レジーム</h2><span>米10年実質金利</span><b>{}</b><h2>マクロ圧力</h2>'
            '<span>HY OAS</span> <b>{}</b> <span>DTWEXBGS（広義ドル・日次）</span> <b>{}</b>')
    out = ad.fix_macro_verdict(base.format("警戒", "警戒", "警戒"))
    assert "まちまち" in out and "信用スプレッド・ドル高・実質金利は警戒域" in out and "後押し" not in out
    calm = base.format("平常", "やや警戒", "警戒")
    assert ad.fix_macro_verdict(calm) == calm


def test_high_zone_marks_and_records():
    idx = pd.bdate_range("2025-06-02", periods=300)
    q = pd.Series(np.linspace(100, 200, 300), index=idx)
    q.iloc[-1] = 190.0                                                    # about 5% off the high on the last day
    d0, d1, d2 = (str(idx[i].date()) for i in (-30, -29, -1))
    ledger = {"sessions": {d0: {"best": [{"t": "AAA"}]}, d1: {"best": []}, d2: {"best": [{"t": "BBB"}]}}}
    frame = pd.DataFrame([{"ticker": t, "date": d, "open": 10.0, "close": 11.0} for t in ("AAA", "BBB") for d in idx])
    rate = pd.Series(4.0, index=pd.bdate_range(end=idx[-1], periods=900))
    rate.iloc[-41:-25] = 4.5                                              # d0 and d1: up half a point in 20 sessions
    st = hz.build(frame, q, ledger, d2, rate)
    assert st["near"] is False and st["dist"] == -4.8 and st["today"] == ["BBB"] and st["logged"] == 2
    g = st["groups"]
    assert g["near"]["n"] == g["rate"]["n"] == g["any"]["n"] == 1 and g["any"]["r20"] == 10.0 and g["none"] == g["none"] | {"n": 1, "n20": 0}
    assert st["rate"]["hot"] is False and st["rate"]["y"] == 4.0
    page = '<html><head></head><body><div id="mc57-swing-screener">x</div></body></html>'
    out = hz.apply(page, st)
    assert out.index("mc57-swing-screener") < out.index('id="high-zone"') and hz.embedded_state(out) == st
    assert hz.rerender(out, ROOT) == out
    near = hz.card_html(st | {"near": True, "dist": -0.4})
    assert "新規を見送る日" in near and "ルールどおり買いの対象のまま" in near
    only_rate = hz.card_html(st | {"rate": {"chg": 0.31, "line": 0.18, "y": 5.1, "hot": True}})
    assert "金利急上昇に点灯" in only_rate and "新規を見送る日" in only_rate
    bare = hz.build(frame, q, ledger, d2)                                 # no yields: the first mark still works
    assert bare["rate"] is None and "未取得" in hz.card_html(bare) and bare["groups"]["near"]["n"] == 1
    assert hz.build(frame, q, ledger, "2030-01-01") is None


def test_yield_closes_are_kept_and_extended(tmp_path):
    (tmp_path / "seed").mkdir()
    (tmp_path / hz.RATE_SEED).write_text(json.dumps({"closes": {"2026-12-17": 4.0, "2026-12-18": 4.1}}), encoding="utf-8")
    new = pd.Series([9.9, 4.2, 4.3, 4.4], index=pd.to_datetime(["2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"]))
    s = hz.extend_rate(tmp_path, new, "2026-12-21")
    assert s.to_list() == [4.0, 4.2, 4.3] and hz.load_rate(tmp_path) == {"2026-12-17": 4.0, "2026-12-18": 4.2, "2026-12-21": 4.3}
    assert hz.rate_marks(s)["hot"].isna().all()
    stored = hz.load_rate(ROOT)
    assert min(stored) <= "2023-01-31" and hz.rate_marks(pd.Series({pd.Timestamp(k): v for k, v in stored.items()}))["hot"]["2026-10-05"]


def test_the_published_max_dd_carries_the_correction():
    import rules_tab
    import track_record
    from backtest_summary import RECHECK_NOTE
    assert RECHECK_NOTE in rules_tab.rules_html() and RECHECK_NOTE in track_record.backtest_html()
    assert "許容の−30%前後）。" not in rules_tab.rules_html()
    assert json.dumps(RECHECK_NOTE, ensure_ascii=False).count("−39.7%") == 1
