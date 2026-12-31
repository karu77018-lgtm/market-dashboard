"""2026-12-31: a queued refresh publishes on top of main, and 成績 shows what reaches the owner's hands."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
WORKFLOW = (ROOT / ".github/workflows/refresh-source-mc57.yml").read_text(encoding="utf-8")


def _git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


def _push_script() -> str:
    block = WORKFLOW.split("id: publish\n", 1)[1].split("- name: Fail after publication", 1)[0]
    body = block[block.index("          for attempt in"):]
    return "set -e\nexport GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t\n" + re.sub(r"^ {10}", "", body, flags=re.M)


def _commit(cwd, name, text):
    (cwd / name).write_text(text)
    _git(cwd, "add", name)
    _git(cwd, "commit", "-m", f"{name} {text}")


@pytest.fixture
def repos(tmp_path):
    hub, other, run = tmp_path / "hub.git", tmp_path / "other", tmp_path / "run"
    _git(tmp_path, "init", "--bare", "-b", "main", str(hub))
    _git(tmp_path, "clone", str(hub), str(other))
    _git(other, "checkout", "-B", "main")
    _commit(other, "page", "old")
    _commit(other, "code", "old")
    _git(other, "push", "origin", "main")
    _git(tmp_path, "clone", "--depth", "1", f"file://{hub}", str(run))
    return hub, other, run


def test_the_refresh_starts_from_the_newest_main():
    job = WORKFLOW.split("\n  refresh:\n", 1)[1].split("\n  market_alert:\n", 1)[0]
    assert "with: {ref: main, fetch-depth: 1}" in job and "github.sha" not in job and "GITHUB_SHA" not in job
    assert job.index("CODE_SHA=$(git rev-parse HEAD)") < job.index("Restore audited source assets")
    assert job.count("$CODE_SHA") == 4 and 'os.environ["CODE_SHA"]' in job


def test_a_push_during_the_run_no_longer_loses_the_page(repos):
    hub, other, run = repos
    _commit(other, "code", "new")
    _git(other, "push", "origin", "main")
    _commit(run, "page", "new")
    subprocess.run(["bash", "-e", "-c", _push_script()], cwd=run, check=True, capture_output=True)
    assert _git(hub, "show", "main:page") == "new" and _git(hub, "show", "main:code") == "new"


def test_a_conflicting_publication_is_kept(repos):
    hub, other, run = repos
    _commit(other, "page", "theirs")
    _git(other, "push", "origin", "main")
    _commit(run, "page", "ours")
    done = subprocess.run(["bash", "-e", "-c", _push_script()], cwd=run, capture_output=True, text=True)
    assert done.returncode == 1 and "not publishing" in done.stdout
    assert _git(hub, "show", "main:page") == "theirs"


def test_reality_block():
    import backtest_summary as bt
    import track_record as tr
    h = tr.reality_html()
    assert h.count('class="cur"') == 2 and "70.4%" in h and "−23.1%" in h and "50.2%" in h and "42%" in h
    assert [r[1] for r in bt.SHARE] == sorted((r[1] for r in bt.SHARE), reverse=True)
    assert [r[3] for r in bt.SHARE] == sorted((r[3] for r in bt.SHARE), reverse=True)
    page = tr.tab_html(None, [])
    assert page.count('id="track-reality"') == 1 and page.index("track-reality") < page.index("過去検証（")
