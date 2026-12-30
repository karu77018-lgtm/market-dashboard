"""検索 tab: rows follow the site's definitions, presets use known fields, one tab after a re-render."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import stock_finder as sf  # noqa: E402

PAGE = "<html><head></head><body><nav><a class='tabx' href='#t-today'>Setups</a></nav><section id=\"t-today\"></section><footer class='disc'>f</footer></body></html>"
S = "2026-12-29"


def frame(n=600):
    idx, rows = pd.bdate_range(end=S, periods=n), []
    for k in range(30):
        c = 20 * np.exp(np.linspace(0, .08 * k, n))
        rows.append(pd.DataFrame({"ticker": f"T{k}", "date": idx, "open": c, "high": c * 1.02, "low": c * .98, "close": c, "volume": 2e6 + 1e5 * k}))
    f = pd.concat(rows, ignore_index=True)
    t = f["ticker"].eq("T29") & f["date"].ge(idx[-3])          # three distribution days at the end of the strongest stock
    f.loc[t, "close"] *= [.99, .98, .97]
    f.loc[t, "volume"] *= [2, 3, 4]
    return f, pd.Series(np.full(n, 100.), index=idx)


def rows(**k):
    f, spy = frame()
    st = sf.compute(f, {"T28": {"sec": "2. 半導体", "sth": "チップ"}}, S, spy, **k)
    return st, {r[0]: dict(zip(st["cols"], r)) for r in st["rows"]}


def test_rows_follow_the_site_definitions():
    st, r = rows(marks={"T28": "本命"}, earnings={"T28": {"r": "2027-01-05"}}, themes={"T28": ["量子"]}, gate=False)
    a, b = r["T28"], r["T29"]
    assert a["tt"] == a["sar"] == a["liq"] == 1 and a["age"] == 0 and a["gap"] == 0 and a["dist"] == 0
    assert b["dist"] == 3 and b["age"] == 3 and 1 < b["gap"] < 4
    assert a["er"] == 4 and st["sths"][a["sth"]] == "チップ" and st["themes"][a["th"][0]] == "量子" and a["mark"] == "本命"
    assert r["T0"]["rs"] > r["T28"]["rs"] and st["gate"] is False and not r["T0"]["surge"]
    f, spy = frame()
    assert sf.compute(f, {}, "2026-12-30", spy) is None


def test_presets_and_fields_are_known_to_the_script():
    known = set(re.findall(r"(\w+):function\(r", sf.JS))
    assert {f[0] for f in sf.FIELDS} <= known and all(set(p[2]) <= known for p in sf.PRESETS)
    offered = {f[0]: {v for v, _ in f[3]} for f in sf.FIELDS}
    assert all(v in offered[k] for p in sf.PRESETS for k, v in p[2].items() if k in offered)


def test_tab_is_inserted_once_and_only_with_data(tmp_path):
    assert sf.rerender(PAGE, tmp_path) == PAGE
    (tmp_path / "chart-data").mkdir()
    (tmp_path / sf.DATA).write_text(json.dumps({}), encoding="utf-8")
    once = sf.rerender(PAGE, tmp_path)
    assert sf.rerender(once, tmp_path) == once and once.count(f'<section id="{sf.TAB_ID}"') == 1 and once.count('href="#t-find"') == 1
    assert "__" not in once[once.index("(function(){"):once.index("</script>")]
