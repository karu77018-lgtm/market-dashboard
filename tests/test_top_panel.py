from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import top_panel as tp  # noqa: E402
import tqqq_rule as tq  # noqa: E402

PAGE = '<html><head></head><body><div class="wrap"><nav>n</nav></div></body></html>'
OFF = {"on": False, "picks": 0, "prev_pct": 100}


def test_action_follows_target_changes():
    act = lambda now, was, pct=100, entry=None: tp.action({"target": now}, None if was is None else {"target": was}, pct, entry)
    assert act(0, 0)[:2] == ("hold", "TQQQは買わない")
    assert act(0.25, 0)[:2] == ("buy", "TQQQを25%買う")
    assert act(0.5, 0.25)[:2] == ("buy", "TQQQを50%へ増やす")
    assert act(0.25, 1.0)[:2] == ("sell", "TQQQを25%へ減らす")
    assert act(0, 0.25)[:2] == ("sell", "TQQQを全部売る")
    assert act(0.75, 0.75)[:2] == ("hold", "TQQQは75%のまま")
    # the sleeve share switched (不調 100% -> 好調 0%): the target is unchanged but the TQQQ is sold
    assert act(0.5, 0.5, 0, {"on": True, "picks": 0, "prev_pct": 100})[:2] == ("sell", "TQQQを全部売る")
    assert act(0, 0, 100, OFF)[2] == "個別株は新規停止"
    assert act(0, 0, 100, {"on": True, "picks": 2, "prev_pct": 100}) == ("buy", "TQQQは買わない", "個別株は本命2件を買う")


def test_one_card_replaces_the_separate_bottom_cards():
    old = PAGE.replace("<nav>", '<div class="bta-card" id="bottom-alert-card"><div>a</div></div>'
                       '<div class="bck-card" id="bottom-check-card"><div>b</div></div><nav>').replace(
                       "</head>", '<style id="bottom-alert-style">x</style><style id="bottom-check-style">y</style></head>')
    led = tq.new_ledger()
    led["days"] = {"2026-12-17": {"target": 0.0, "ens_avg": 0.0}, "2026-12-18": {"target": 0.25, "ens_avg": 0.2}}
    check = {"day": "2026-12-18", "cls": "on", "word": "調整の底候補＋FTD", "msg": "m", "fired": True, "stale": "", "parts": "p",
             "rows": [("FTD", "あり", "割れで取消", True)]}
    alert = {"day": "2026-12-18", "cls": "watch", "word": "監視中", "msg": "", "fired": False, "rows": [("VIX", "21", "33以上", False)]}
    bottom = tp.bottom_fold(alert, check)
    assert "調整の底候補＋FTD</span></summary>" in bottom and "底アラート：監視中" in bottom and "tqr-l-go" not in bottom
    out = tq.apply_top(old, led, 100, stock=0.0, bottom=bottom)
    assert "bottom-alert" not in out and "bottom-check" not in out and "<div>a</div>" not in out
    assert 'data-action="buy"' in out and "TQQQを25%買う" in out and out.count('id="top-panel-style"') == 1
    assert out.count("<div") == out.count("</div>") and out.count("<details") == out.count("</details>")
    assert tq.apply_top(out, led, 100, stock=0.0, bottom=bottom) == out


def test_missing_input_never_shows_a_trade():
    led = tq.new_ledger()
    led["days"] = {"2026-12-17": {"target": 0.0}, "2026-12-18": {"target": 0.25}}
    out = tq.apply_top(PAGE, led, 100, stock=0.0, session="2026-12-21")
    assert 'data-action="hold"' in out and "前日の比率のまま" in out and "25%買う" not in out
    assert tp.bottom_fold(None, None) == ""
