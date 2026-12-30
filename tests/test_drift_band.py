"""目標が同じ間、TQQQは総資産の10%以上ずれた時だけ直す（2026-12-30）。表示と文章だけで、モデルの計算は変えない。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rules_tab  # noqa: E402
import swing_allocation as sa  # noqa: E402
import top_panel  # noqa: E402


def _note(now, before):
    rec, prev = {"target": now}, {"target": before}
    todo = top_panel.action(rec, prev, 100, None)
    return top_panel.note(rec, todo[0], 100, None, todo[1].endswith("のまま"))


def test_band_is_shown_only_while_the_target_is_unchanged():
    assert sa.DRIFT_BAND == 0.10
    assert "総資産の10%未満なら動かさない" in _note(0.5, 0.5)
    assert "動かさない" not in _note(0.5, 0.25)
    assert "動かさない" not in _note(0.25, 0.5)
    assert "動かさない" not in _note(0.0, 0.0)


def test_rules_tab_states_the_band():
    assert "総資産の10%以上になった時だけ直す" in rules_tab._tqqq_section()
