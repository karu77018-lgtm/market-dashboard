"""Every tab opens the same ticker detail when a name is tapped."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import stage_map  # noqa: E402
from enhance_source_mc57 import SCRIPT  # noqa: E402


def test_stage_names_open_the_common_detail_first():
    assert "det(D.t[i])?window.showDet(D.t[i]):show(i)" in stage_map.JS
    assert "window.stageWeek=" in stage_map.JS and "window.stageWeek" in SCRIPT


def test_names_without_the_tap_attribute_are_covered():
    for sel in (".rgchip", ".nv-nm b", ".opl-bad b", ".w30row-h b", "#t-port td.l.tk"):
        assert sel in SCRIPT
