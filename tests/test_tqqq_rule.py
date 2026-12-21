from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import tqqq_rule as tq  # noqa: E402

DAYS = [d.date().isoformat() for d in pd.bdate_range("2025-01-01", periods=320)]


def market(hy_obs: int = 150, drop_last_hy: bool = False) -> dict:
    rng = np.random.default_rng(7)
    q = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.012, len(DAYS))))
    q[200:240] *= np.linspace(1, 0.78, 40)            # a drawdown to exercise the emergency modes
    q[240:] *= 0.78
    t = 30 * (q / q[0]) ** 3
    vix = 15 + 20 * (np.arange(len(DAYS)) % 90 == 0)
    rows = lambda px, vol=1e6: [{"date": d, "open": float(p) * 0.999, "high": float(p) * 1.01,
                                  "low": float(p) * 0.99, "close": float(p), "volume": vol} for d, p in zip(DAYS, px)]
    hy_days = DAYS[-hy_obs:-1] if drop_last_hy else DAYS[-hy_obs:]
    return {"series": {"QQQ": rows(q), "TQQQ": rows(t), "^VIX": rows(vix), "GC=F": rows(2000 + np.arange(len(DAYS)))},
            "fred": {"series": {"BAMLH0A0HYM2": {"history": [{"date": d, "value": 3.0 + 0.5 * (i > 100)}
                                                             for i, d in enumerate(hy_days)]},
                                "DGS3MO": {"history": [{"date": d, "value": 4.0} for d in DAYS]}}}}


def test_frame_keeps_price_history_and_requires_latest_hy():
    f = tq.frame_from_market(market())
    assert f is not None and len(f) == len(DAYS)          # FRED shorter than prices: price rows kept
    assert f["hy"].iloc[:100].isna().all() and f["hy"].iloc[-1] == 3.5
    lag = tq.frame_from_market(market(drop_last_hy=True))      # FRED one day behind: carried forward
    assert lag is not None and lag["hy"].iloc[-1] == 3.5
    m = market()
    m["fred"]["series"]["BAMLH0A0HYM2"]["history"] = []
    assert tq.frame_from_market(m) is None


def test_frame_does_not_need_gold_and_money_outside_tqqq_is_cash():
    m = market()
    del m["series"]["GC=F"]
    f = tq.frame_from_market(m)                            # gold is no longer an input (2026-10-18)
    assert f is not None and f["gold"].isna().all()
    m = market()
    m["series"]["GC=F"] = m["series"]["GC=F"][:-6]          # stale gold does not block the target
    assert tq.frame_from_market(m) is not None
    assert tq.frame_from_market(market())["gopen"].notna().all()  # still recorded when present
    out, _ = tq.compute_frame(tq.frame_from_market(market()))
    assert (out["gold"][~np.isnan(out["gold"])] == 0).all()


def test_fund_bars_cash_only_from_the_switch_date():
    led = tq.new_ledger()
    led["days"] = {
        "2026-10-16": {"target": 0.25, "gold": 0.75, "tqqq": 100.0, "tqqq_open": 100.0, "gold_px": 10.0, "rf": 0.0428},
        "2026-10-19": {"target": 0.25, "gold": 0.0, "tqqq": 110.0, "tqqq_open": 100.0,
                       "gold_open": 10.0, "gold_px": 20.0, "rf": 0.0428},
    }
    b = tq.fund_bars(led)
    # 10-16's frozen gold weight is not bought on 10-19, and the cash earns no interest
    assert abs(b["2026-10-19"]["close"] - (1 + 0.25 * 0.10)) < 1e-12


def test_incremental_ledger_equals_one_shot():
    f = tq.frame_from_market(market())
    one = tq.update(tq.new_ledger(), f, DAYS[-1])
    step = tq.update(tq.new_ledger(), f, DAYS[250])
    for d in DAYS[251:]:
        step = tq.update(step, f, d)
    assert json.dumps(step, sort_keys=True) == json.dumps(one, sort_keys=True)
    assert min(one["days"]) == DAYS[tq.FIRST_RECORD] and one["last_day"] == DAYS[-1]   # full 52-week window
    assert tq.update(copy.deepcopy(one), f, DAYS[-1]) == one          # frozen once written
    assert all(r["target"] in (0.0, 0.25, 0.5, 0.75, 1.0) for r in one["days"].values())


def test_update_never_restarts_a_ledger_it_cannot_join():
    f = tq.frame_from_market(market())
    led = tq.update(tq.new_ledger(), f, DAYS[300])
    frozen = copy.deepcopy(led)
    gap = f.drop(index=pd.Timestamp(DAYS[300]))              # the download lost the ledger's last day
    assert tq.update(copy.deepcopy(led), gap, DAYS[-1]) == frozen


def test_capitulation_hold_is_retired(monkeypatch):
    n = 40
    ind = {"rfast": np.zeros(n, bool), "vol": np.full(n, 0.5), "dd52": np.zeros(n), "ret10": np.zeros(n),
           "cap": np.ones(n, bool), "golden": np.ones(n, bool), "hy_calm": np.zeros(n, bool),
           "hy_wide": np.zeros(n, bool), "d200": np.zeros(n), "gold_up": np.zeros(n, bool), "tqc": np.full(n, 100.0)}
    out, st = tq.run(ind, 0, {"cap_on": True, "cap_d": 3, "cap_ent": 100.0})   # an old hold in the ledger state ends
    assert not out["cap_hold"].any() and not st["cap_on"] and (out["target"] == 0).all()


def test_switch_half_only_and_new_thresholds():
    assert (tq.W_SWITCH, tq.W_HOLD) == (1.0, 0.0) and tq.FULL_DAYS == 30
    assert tq.HY_WIDE == 1.075 and tq.EMERG_SCALE == 0.25
    n = 30
    ind = {"rfast": np.ones(n, bool), "vol": np.full(n, 0.5), "dd52": np.full(n, -0.20), "ret10": np.zeros(n),
           "cap": np.zeros(n, bool), "golden": np.zeros(n, bool), "hy_calm": np.ones(n, bool),
           "hy_wide": np.zeros(n, bool), "d200": np.zeros(n), "gold_up": np.zeros(n, bool), "tqc": np.full(n, 100.0)}
    out, _ = tq.run(ind)
    # emergency (-20% from the high): 1 - 0.20/0.25 = 0.2 -> the 25% step; the HY calm no longer ends it
    assert out["md_switch"].all() and (out["target"] == 0.25).all()


def test_capitulation_hold_does_not_reenter_on_its_exit_bar(monkeypatch):
    monkeypatch.setattr(tq, "USE_CAPITULATION", True)       # the retired part still behaves as before
    n = 40
    ind = {"rfast": np.zeros(n, bool), "vol": np.full(n, 0.5), "dd52": np.zeros(n), "ret10": np.zeros(n),
           "cap": np.zeros(n, bool), "golden": np.ones(n, bool), "hy_calm": np.zeros(n, bool),
           "hy_wide": np.zeros(n, bool), "d200": np.zeros(n), "gold_up": np.zeros(n, bool), "tqc": np.full(n, 100.0)}
    ind["cap"][[0, 16, 17]] = True                            # still signalling on the 16th day (expiry)
    out, _ = tq.run(ind)
    assert out["cap_hold"][:16].all() and not out["cap_hold"][16] and out["cap_hold"][17]
    ind["cap"][:] = False
    ind["cap"][[0, 3]] = True
    ind["tqc"][3:] = 80.0                                     # -20%: stopped on day 3 while signalling
    out, _ = tq.run(ind)
    assert out["cap_hold"][:3].all() and not out["cap_hold"][3:].any()


def test_fund_bars_trade_next_open_and_mark_gold_and_bills():
    led = tq.new_ledger()
    led["days"] = {
        "2026-01-02": {"target": 1.0, "gold": 0.0, "tqqq": 100.0, "tqqq_open": 100.0, "gold_px": 10.0, "rf": 0.0},
        "2026-01-05": {"target": 0.5, "gold": 0.5, "tqqq": 110.0, "tqqq_open": 105.0,
                       "gold_open": 10.0, "gold_px": 10.0, "rf": 0.0},
        "2026-01-06": {"target": 0.5, "gold": 0.5, "tqqq": 110.0, "tqqq_open": 110.0,
                       "gold_open": 11.0, "gold_px": 12.0, "rf": 0.0},
    }
    b = tq.fund_bars(led)
    assert b["2026-01-02"] == {"open": 1.0, "close": 1.0}
    # 01-02's 100% TQQQ is bought at the 01-05 open (105) and marked at its close
    assert abs(b["2026-01-05"]["open"] - 1.0) < 1e-12 and abs(b["2026-01-05"]["close"] - 110 / 105) < 1e-12
    # 01-05's 50/50 is bought at the 01-06 opens: gold's overnight move (10 -> 11) is not credited,
    # and the day return is the weighted sum (0.5 x 0% + 0.5 x 12/11-1), not a compounded product
    nav = 110 / 105
    assert abs(b["2026-01-06"]["open"] - nav) < 1e-12
    assert abs(b["2026-01-06"]["close"] - nav * (1 + 0.5 * (12 / 11 - 1))) < 1e-12


def test_top_card_states_total_asset_shares(tmp_path: Path):
    led = tq.new_ledger()
    led["days"] = {"2026-10-07": {"target": 0.75, "gold": 0.25, "trend": True, "hy": 3.0}}  # old frozen gold is ignored
    page = '<html><head></head><body><div class="wrap"><nav>n</nav></div></body></html>'
    out = tq.apply_top(page, led, 50, stock=0.6, session="2026-10-07")
    assert out.index(tq.CARD_ID) < out.index("<nav") and out.count(f'id="{tq.CARD_ID}"') == 1
    # idle 40% x sleeve 50% = 20%: TQQQ 75% of it = 15%, cash 25%
    assert "資産全体の目標配分（翌営業日）" in out
    for name, v in (("個別株", "60%"), ("TQQQ", "15%"), ("現金", "25%")):
        assert f"{name} <b>{v}</b>" in out, name
    assert ">金 <b>" not in out and "短期国債" not in out
    assert "平時" in out and "判定のまま" not in out
    assert tq.apply_top(out, led, 50, stock=0.6, session="2026-10-07") == out
    assert out.count('id="tqqq-rule-style"') == 1
    stale = tq.apply_top(page, led, 50, stock=0.6, session="2026-10-08")
    assert "2026-10-08の入力が欠けたため、2026-10-07の判定のままです" in stale
    plain = tq.apply_top(page, led, 100, stock=None)
    assert "個別株以外のお金の配分" in plain and "TQQQ <b>75%</b>" in plain and "現金 <b>25%</b>" in plain
    assert "<td>37.5%</td>" in plain                          # 50% in stocks -> 50% x 100% x 75%
    led["days"]["2026-10-08"] = {"target": 0.0, "gold": 1.0, "alarm": True}
    out2 = tq.apply_top(out, led, 100, stock=0.5)
    assert out2.count(f'id="{tq.CARD_ID}"') == 1 and "過熱警報" in out2
    assert "判定不可" in tq.apply_top(page, None, 50)


def test_hy_uses_only_values_published_before_the_session():
    s = pd.Series({pd.Timestamp("2026-10-02"): 3.10, pd.Timestamp("2026-10-05"): 3.12,
                   pd.Timestamp("2026-10-06"): 3.03, pd.Timestamp("2026-10-07"): 3.09})
    got = tq.known_before(s, pd.DatetimeIndex(["2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08"]))
    assert list(got) == [3.10, 3.12, 3.03, 3.09]          # Monday uses Friday's; never the same day's value


def test_legacy_inventory_is_read_only_and_explicitly_historical(tmp_path):
    import track_record as tr
    import track_portfolio as tp
    led = tr.new_ledger()
    led['rule'] = 'swing-v2-max6'
    old = tp.new_portfolio('2026-10-05', legacy_tqqq=True)
    old['equity'] = [['2026-10-05', 1, 100], ['2026-10-08', 1, 100]]
    old['last_day'] = '2026-10-08'
    old['cash'] = .245
    old['positions'] = {'AAA': {'shares': .0067, 'last': 100}}
    old.pop('rule'); old.pop('sleeve')
    led['portfolio'] = old
    tr.save(led, tmp_path / tr.LEDGER)
    before = (tmp_path / tr.LEDGER).read_bytes()
    state = tq.holding_state(tmp_path)
    assert abs(state['stock'] - .67) < 1e-12 and state['as_of'] == '2026-10-08'
    assert state['inherited'] and state['sleeve'] == 'QQQ'
    assert abs(state['stock'] + state['cash'] + state['sleeve_share'] - 1) < 1e-12
    text = tq.card_html('2026-10-08', {'target': .25}, 50, top=True, stock=state['stock'], holdings=state)
    assert 'TQQQ <b>4.1%</b>' in text and '現金 <b>28.9%</b>' in text
    assert '個別株 <b>67%</b>（ルール運用の今の保有1銘柄）' in text
    assert '資産全体の目標配分（翌営業日）' in text and 'SHA' not in text
    assert (tmp_path / tr.LEDGER).read_bytes() == before


def test_pending_stock_share_shows_idle_money_target_and_explicit_wait():
    rec = {'target': .25, 'gold': 0, 'trend': True}
    out = tq.card_html('2026-10-08', rec, 50, top=True, stock=None)
    assert '資産全体の比率は下の表で' in out
    assert 'TQQQ <b>12.5%</b>' in out
    assert '現金 <b>87.5%</b>' in out
    assert '資産全体の配分（今日の目標）' not in out
    assert '個別株 <b>' not in out and '80%' not in out
    assert '個別株以外のお金の配分（今日の目標）' in out


def test_primary_model_preferred_over_old_holdings_with_reconstruction_provenance(tmp_path):
    import track_record as tr
    import track_portfolio as tp

    led = tr.new_ledger()
    old = tp.new_portfolio('2026-10-05', legacy_tqqq=True)
    old.update(equity=[['2026-10-05', 1, 100], ['2026-10-08', 1, 100]],
               last_day='2026-10-08', cash=.245,
               positions={'OLD': {'shares': .0067, 'last': 100}})
    led['portfolio'] = copy.deepcopy(old)
    led['current_portfolio'] = copy.deepcopy(old)
    modeled = tp.new_portfolio('2026-10-05')
    modeled.update(equity=[['2026-10-05', 1, 100], ['2026-10-08', 1, 100]],
                   last_day='2026-10-08', cash=.191597,
                   positions={t: {'shares': weight / 100, 'last': 100}
                              for t, weight in [('AAA', .22), ('BBB', .215), ('CCC', .20), ('DDD', .173403)]})
    modeled['reconstruction'] = {'kind': 'chart-ohlcv-backcast', 'as_of': '2026-10-08',
                                 'generated_at': '2026-10-09T06:50:00Z', 'input_commit': 'abc123',
                                 'inputs': {'chart-data/AAA.json': 'abc456'},
                                 'price_note': '修正後のチャート価格を使用'}
    led['modeled_portfolio'] = modeled
    tr.save(led, tmp_path / tr.LEDGER)
    before = (tmp_path / tr.LEDGER).read_bytes()

    state = tq.holding_state(tmp_path)
    assert abs(state['stock'] - .808403) < 1e-12
    assert abs(state['cash'] - .191597) < 1e-12 and abs(state['sleeve_share']) < 1e-12
    assert {p['ticker'] for p in state['positions']} == {'AAA', 'BBB', 'CCC', 'DDD'}
    assert not state['inherited'] and state['source'] == 'modeled_portfolio'
    assert state['reconstruction'] == modeled['reconstruction']
    assert state['label'] == '新ルールで再計算した保有モデル'
    assert abs(tq.stock_share(tmp_path) - .808403) < 1e-12

    text = tq.card_html('2026-10-08', {'target': .25}, 50, top=True, stock=state['stock'], holdings=state)
    assert '個別株 <b>80.8%</b>（ルール運用の今の保有4銘柄）' in text
    assert 'TQQQ <b>2.4%</b>' in text and '現金 <b>16.8%</b>' in text
    assert 'width:80.84%' in text  # stock weight is not rounded before residual target math
    assert '目標配分（翌営業日）' in text and 'abc123' not in text
    assert '旧配分から引き継ぎ' not in text and '20%ずつに買い直していません' not in text
    assert (tmp_path / tr.LEDGER).read_bytes() == before


def test_reconstruction_labels_escape_price_note_and_source_metadata():
    state = {'as_of': '2026-10-08', 'stock': .8, 'cash': .2, 'sleeve_share': 0,
             'sleeve': 'TQQQルール枠（NAV）', 'positions': [], 'inherited': False,
             'source': 'modeled_portfolio',
             'reconstruction': {'kind': 'chart-ohlcv-backcast', 'as_of': '2026-10-08',
                                'price_note': '<script>unsafe</script>', 'input_commit': '"quoted"'}}
    text = tq.holdings_html(state)
    assert '<script>unsafe</script>' not in text
    assert '&lt;script&gt;unsafe&lt;/script&gt;' in text
    assert 'data-reconstruction-input-commit="&quot;quoted&quot;"' in text


def test_fully_invested_model_says_there_is_no_idle_money():
    out = tq.card_html('2026-10-09', {'target': .25, 'gold': 0, 'trend': True}, 50, top=True, stock=1.0,
                       holdings={'positions': [1, 2, 3, 4, 5]})
    assert '今は余剰資金がありません' in out and '以外の <b>0%</b>' not in out
    assert '個別株 <b>100%</b>' in out


def test_card_dates_older_holdings_and_flags_stale_prices():
    hold = {'as_of': '2026-10-08', 'positions': [{'ticker': 'A', 'share': .5, 'stale': True},
                                                  {'ticker': 'B', 'share': .3, 'stale': False}]}
    out = tq.card_html('2026-10-09', {'target': .25, 'gold': 0, 'trend': True}, 50, top=True, stock=.8, holdings=hold)
    assert 'ルール運用の10/08時点の保有2銘柄' in out and 'うち1銘柄は最新の株価が取れず' in out
    cur = tq.card_html('2026-10-08', {'target': .25, 'gold': 0, 'trend': True}, 50, top=True, stock=.8,
                       holdings={**hold, 'positions': [{'ticker': 'B', 'share': .8, 'stale': False}]})
    assert 'ルール運用の今の保有1銘柄' in cur and '最新の株価' not in cur


def test_surge_alert_needs_60_sessions_and_never_says_sell():
    eq = [[f"d{i:03d}", 1.0, None] for i in range(10)]
    st = tq.surge_state({"equity": eq})
    assert st == {"ready": False, "left": 51}
    assert "あと51営業日" in tq.surge_html(st)
    eq = [[f"d{i:03d}", 1.0 + (0.6 if i == 60 else 0.0), None] for i in range(61)]
    on = tq.surge_state({"equity": eq})
    assert on["ready"] and on["on"] and abs(on["r60"] - 0.6) < 1e-12
    h = tq.surge_html(on)
    assert "振り落とし注意" in h and "+60%" in h and "売る合図ではない" in h
    eq[-1][1] = 1.4
    off = tq.surge_state({"equity": eq})
    assert not off["on"] and 'data-surge="off"' in tq.surge_html(off)
    card = tq.card_html("2026-10-09", {"target": .25, "trend": True}, 60, top=True, stock=0.0,
                        holdings={"equity": [[f"d{i:03d}", 1.0, None] for i in range(10)], "positions": []})
    assert 'data-surge="pending"' in card
    assert tq.surge_html(tq.surge_state(None)) == ""


def test_surge_uses_backtest_seed_until_the_model_has_60_sessions():
    model = [[f"2026-10-{d:02d}", v, None] for d, v in ((5, 1.0), (6, 0.9))]
    seed = {"equity": [[f"2026-07-{d:02d}", 0.5] for d in range(1, 32)] + [[f"2026-08-{d:02d}", 0.5] for d in range(1, 32)]
            + [["2026-10-05", 1.0]]}
    st = tq.surge_state({"equity": model, "surge_seed": seed})
    assert st["ready"] and abs(st["r60"] - (0.9 / 0.5 - 1)) < 1e-12 and st["on"]
    assert st["seeded_to"] == "2026-08-31"
    assert "08/31以前は現行ルールの過去検証" in tq.surge_html(st)
    full = [[f"d{i:03d}", 1.0, None] for i in range(61)]
    assert tq.surge_state({"equity": full, "surge_seed": seed})["seeded_to"] is None


def test_full_bottom_runs_31_sessions_only_after_a_fresh_shock():
    n = 40
    ind = {"rfast": np.zeros(n, bool), "vol": np.full(n, 0.6), "dd52": np.full(n, -0.3), "ret10": np.zeros(n),
           "cap": np.zeros(n, bool), "golden": np.zeros(n, bool), "hy_calm": np.zeros(n, bool),
           "hy_wide": np.ones(n, bool), "d200": np.zeros(n), "gold_up": np.zeros(n, bool), "tqc": np.full(n, 100.0)}
    big = np.zeros(n, bool); big[5] = True
    out, st = tq.run({**ind, "big": big, "fear_age": np.full(n, 12.0)})
    assert out["full"][5:36].all() and not out["full"][:5].any() and not out["full"][36:].any()
    assert (out["target"][5:36] == 1.0).all() and out["target"][36] <= 0.25      # HY cap again afterwards
    assert out["full_left"][5] == 31 and st["full"] == 0
    old, _ = tq.run({**ind, "big": big, "fear_age": np.full(n, 31.0)})          # long fear: no full
    assert not old["full"].any()
    # incremental runs carry the countdown through the ledger state
    a, sa = tq.run({**ind, "big": big, "fear_age": np.full(n, 12.0)}, 0, None)
    part, s1 = tq.run({k: v[:10] for k, v in {**ind, "big": big, "fear_age": np.full(n, 12.0)}.items()})
    rest, _ = tq.run({**ind, "big": big, "fear_age": np.full(n, 12.0)}, 10, s1)
    assert np.array_equal(rest["full"][10:], a["full"][10:])
    assert tq.run(ind, 0, {"cur": 0.0})[1]["full"] == 0                         # old ledger state without the key


def test_full_bottom_words_and_sleeve_share():
    import breakout_health as bh
    word, cls = tq.summary_words({"full": True, "full_left": 21, "hy_wide": True})
    assert word.startswith("大底フル") and "あと20営業日" in word and cls == "on"
    assert bh.allocation({"on": True}, {"on": True}, "2026-10-20", full=True)[0] == 100
    assert bh.allocation({"on": True}, {"on": True}, "2026-10-20", full=False)[0] == 60
    assert bh.allocation({"on": True}, {"on": True}, "2026-10-29", full=False)[0] == 50


def test_full_bottom_active_reads_the_session_not_a_later_day(tmp_path):
    import json as _json
    led = tq.new_ledger()
    led["days"] = {"2026-10-14": {"full": True, "full_left": 3}, "2026-10-15": {"full": False}}
    (tmp_path / tq.LEDGER).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / tq.LEDGER).write_text(_json.dumps(led), encoding="utf-8")
    assert tq.full_bottom_active(tmp_path) is None
    assert tq.full_bottom_active(tmp_path, session="2026-10-15") is None
    assert tq.full_bottom_active(tmp_path, session="2026-10-14") == {"day": "2026-10-14", "left": 2}


def test_capitulation_chip_states():
    assert tq.capitulation_word({'trend': True, 'cap_hold': False}) == '対象外（トレンド上）'
    assert tq.capitulation_word({'trend': False, 'cap_hold': False}) == '待機'
    rec = {'trend': False, 'cap_hold': True, 'state': {'cap_d': 2.0}}
    assert tq.capitulation_word(rec) == '保有中 3/15日'
    assert tq.capitulation_word({**rec, 'hy_wide': True}).endswith('（上限25%）')
    assert tq.capitulation_word({**rec, 'md_switch': True}).endswith('（緊急モード優先）')
    out = tq.card_html('2026-10-19', {'target': .25, 'gold': 0, 'trend': True}, 100, top=True, stock=0.0)
    assert '投げ売り反発' not in out and '改良案' not in out          # retired parts are not shown on the card


def test_ensemble_target_from_its_start_and_incremental_equals_one_shot(monkeypatch):
    monkeypatch.setattr(tq, "ENSEMBLE_FROM", DAYS[280])
    f = tq.frame_from_market(market())
    one = tq.update(tq.new_ledger(), f, DAYS[-1])
    step = tq.update(tq.new_ledger(), f, DAYS[260])
    for d in DAYS[261:]:
        step = tq.update(step, f, d)
    assert json.dumps(step, sort_keys=True) == json.dumps(one, sort_keys=True)
    before, after = one["days"][DAYS[279]], one["days"][DAYS[280]]
    assert "ens_avg" not in before and "center_target" not in before        # frozen days keep the old rule
    assert after["ensemble"] == tq.ENSEMBLE_N and len(one["state"]["ens"]) == tq.ENSEMBLE_N
    for d in DAYS[280:]:
        r = one["days"][d]
        assert r["target"] in (0.0, 0.25, 0.5, 0.75, 1.0)
        assert abs(r["target"] - round(r["ens_avg"] * 4) / 4) < 1e-9
    json.dumps(one)                                                          # states serialise


def test_ensemble_copies_are_fixed_and_the_centre_copy_is_the_rule():
    a, b = tq.ensemble_params(), tq.ensemble_params()
    assert a == b and len(a) == 60 and a[0] != tq.CENTER
    for k, v in tq.CENTER.items():
        vals = [p[k] for p in a]
        if k == "hy_mult":
            assert all(1 + (v - 1) * 0.74 <= x <= 1 + (v - 1) * 1.26 for x in vals)
        else:
            assert all(min(v * 0.74, v * 1.26) - 1 <= x <= max(v * 0.74, v * 1.26) + 1 for x in vals)
    tq.RAMP_FROM, ramp = "2000-01-01", tq.RAMP_FROM
    try:
        f = tq.frame_from_market(market())
        out, _ = tq.compute_frame(f)
        big, _ = tq.full_bottom_inputs(f)
        t, _ = tq.variant_run(tq.variant_indicators(f, tq.CENTER, big), tq.CENTER)
        assert np.allclose(t, out["target"])
    finally:
        tq.RAMP_FROM = ramp


def test_card_shows_the_ensemble_average_on_the_meter():
    rec = {"target": 0.5, "ens_avg": 0.4583, "ensemble": 60, "trend": True, "hy": 3.1}
    out = tq.card_html("2026-12-15", rec, 100)
    assert "ずらし60通りの平均" in out and 'aria-label="TQQQの買い傾き。ずらし60通りの平均45.8%"' in out
    assert "<span class=on><b>2</b>50%</span>" in out                       # gear = the published target
    assert "75%まで<b>+16.7pt</b>" in out and "25%まで<b>−8.3pt</b>" in out
    old = tq.card_html("2026-12-14", {k: v for k, v in rec.items() if k != "ens_avg"}, 100)
    assert "tqm" not in old                                                  # days before the average: no meter


def test_meter_needle_and_steps():
    import tqqq_meter as tm
    assert (tm._angle(0), tm._angle(0.5), tm._angle(1), tm._angle(1.4)) == (-120, 0, 120, 120)
    assert tm.next_step(0.0917, 0.0) == "25%まで<b>+3.3pt</b>"
    assert tm.next_step(1.0, 1.0) == "75%まで<b>−12.5pt</b>"


def test_two_year_trend_joins_recomputed_seed_and_published_days(tmp_path):
    import tqqq_meter as tm
    root = Path(__file__).resolve().parents[1]
    seed = json.loads((root / tm.SEED).read_text(encoding="utf-8"))["rows"]
    assert seed[0][0] < "2024-12-18" and seed[-1][0] < tq.ENSEMBLE_FROM and [r[0] for r in seed] == sorted({r[0] for r in seed})
    assert all(abs(r[2] - round(r[1] * 4) / 4) < 1e-9 for r in seed)
    led = tq.new_ledger()
    led["days"] = {"2026-12-14": {"target": 0.75, "qqq": 1.0},              # before the average: the seed row stays
                   "2026-12-15": {"target": 0.25, "ens_avg": 0.2, "qqq": 626.53}}
    rows = tm.history(led, root)
    assert len(rows) == tm.DAYS and rows[-1] == ["2026-12-15", 0.2, 0.25, 626.53] and rows[-2] == seed[-1]
    assert tm.history(led, tmp_path) == [rows[-1]] and tm.trend_html([rows[-1]]) == ""
    page = '<html><head></head><body><div class="wrap"><nav>n</nav></div></body></html>'
    out = tq.apply_top(page, led, 100, stock=0.0, root=root)
    assert "計算し直した値" in out and tq.apply_top(out, led, 100, stock=0.0, root=root) == out
    for part in (tm.STYLE_ID, tm.SCRIPT_ID, tq.CARD_ID):
        assert out.count(f'id="{part}"') == 1
