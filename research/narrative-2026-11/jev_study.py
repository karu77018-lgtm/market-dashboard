"""Does Jev's monthly news tone per story add anything to the price-only stage? (local research)

Joins research/narrative-2026-11/jev-backfill.json (one row per story and month) with each story's
relative line vs its benchmark: the same month's relative return (does Jev read the month right?) and
the relative return over the next 21 / 63 sessions from the month's last session (does it lead?).
Also compares high vs low tone inside the same confirmed stage. ~25 months x 29 stories: a first look.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from narrative_stage import align, basket_index, confirmed_stage, features, raw_stage  # noqa: E402

close = pd.read_parquet(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/narr-work/closes.parquet")
led = json.loads((ROOT / "seed/narratives.json").read_text())
bf = json.loads((ROOT / "research/narrative-2026-11/jev-backfill.json").read_text())
rows = [r for r in bf["rows"] if r.get("evaluation") == "backfill-monthly" and r.get("support") is not None]
print("evaluated rows", len(rows), "of", len(bf["rows"]))

lines, stages = {}, {}
for n in led["narratives"]:
    b = led["benchmarks"][n["market"]]
    c = align(close, b)
    f = features(basket_index(c, n["members"]), c[b])
    lines[n["id"]] = f["rel"]
    stages[n["id"]] = confirmed_stage(raw_stage(f))

out = []
for r in rows:
    rel, st = lines[r["id"]], stages[r["id"]]
    m0, m1 = pd.Timestamp(r["window"][0]), pd.Timestamp(r["window"][1])
    inside = rel[(rel.index >= m0) & (rel.index <= m1)]
    before = rel[rel.index < m0]
    if inside.empty or before.empty:
        continue
    end = inside.index[-1]
    pos = rel.index.get_loc(end)
    rec = {"id": r["id"], "month": r["window"][0], "support": r["support"], "weaken": r["weaken"],
           "crowded": r["crowded"], "attention": r["attention"], "headlines": r["headlines"],
           "tone": r["support"] - r["weaken"], "same": inside.iloc[-1] / before.iloc[-1] - 1,
           "stage": st.loc[end]}
    for h in (21, 63):
        rec[f"f{h}"] = rel.iloc[pos + h] / rel.iloc[pos] - 1 if pos + h < len(rel) else np.nan
    out.append(rec)
d = pd.DataFrame(out)
print("joined", len(d), "story-months;", d["id"].nunique(), "stories;", d["month"].min(), "->", d["month"].max())

res = {}
res["corr_same_month"] = round(d["tone"].corr(d["same"], method="spearman"), 3)
for h in (21, 63):
    x = d.dropna(subset=[f"f{h}"])
    res[f"corr_tone_f{h}"] = round(x["tone"].corr(x[f"f{h}"], method="spearman"), 3)
    res[f"corr_crowded_f{h}"] = round(x["crowded"].corr(x[f"f{h}"], method="spearman"), 3)
    res[f"corr_same_f{h}"] = round(x["same"].corr(x[f"f{h}"], method="spearman"), 3)
    res[f"n_f{h}"] = int(len(x))
print(json.dumps(res, indent=1))

d["tone_bin"] = pd.qcut(d["tone"].rank(method="first"), 3, labels=["弱気", "中立", "強気"])
tab = d.groupby("tone_bin", observed=True).agg(n=("f21", "size"), same=("same", "median"),
                                               f21=("f21", "median"), hit21=("f21", lambda s: (s.dropna() > 0).mean()),
                                               f63=("f63", "median"), hit63=("f63", lambda s: (s.dropna() > 0).mean()))
print("\nby tone third\n", tab.round(3))

# inside the same stage: strong vs weak tone (median split within stage)
inner = []
for stg, g in d.groupby("stage"):
    if len(g) < 30:
        continue
    hi = g[g["tone"] >= g["tone"].median()]
    lo = g[g["tone"] < g["tone"].median()]
    inner.append({"stage": stg, "n": len(g), "f21_hi": hi["f21"].median(), "f21_lo": lo["f21"].median(),
                  "f63_hi": hi["f63"].median(), "f63_lo": lo["f63"].median()})
inner = pd.DataFrame(inner)
print("\ninside each stage (median split of tone)\n", inner.round(3))

# the two years separately (only two blocks; the honest split available)
d["year_block"] = np.where(d["month"] < "2025-11-01", "2024-12..2025-10", "2025-11..2026-11")
blk = {}
for k, g in d.groupby("year_block"):
    x = g.dropna(subset=["f21"])
    blk[k] = {"n": int(len(x)), "corr_tone_f21": round(x["tone"].corr(x["f21"], method="spearman"), 3),
              "corr_same_month": round(g["tone"].corr(g["same"], method="spearman"), 3)}
print("\nby year block", json.dumps(blk, ensure_ascii=False))

(ROOT / "research/narrative-2026-11/jev-results.json").write_text(json.dumps({
    "rows": int(len(d)), "correlations": res, "by_tone_third": json.loads(tab.round(4).to_json(orient="index")),
    "inside_stage": json.loads(inner.round(4).to_json(orient="records")), "by_year_block": blk,
}, ensure_ascii=False, indent=1))

# does tone add to the month's own price move? partial rank correlation and a month-demeaned check
x = d.dropna(subset=["f21"]).copy()
r = x[["tone", "same", "f21"]].rank()
def resid(a, b):
    beta = np.polyfit(r[b], r[a], 1)
    return r[a] - np.polyval(beta, r[b])
partial = np.corrcoef(resid("tone", "same"), resid("f21", "same"))[0, 1]
x["tone_dm"] = x["tone"] - x.groupby("month")["tone"].transform("mean")
x["f21_dm"] = x["f21"] - x.groupby("month")["f21"].transform("mean")
dm = x["tone_dm"].corr(x["f21_dm"], method="spearman")
print("partial corr tone~f21 | same-month move:", round(partial, 3), " same-month cross-section:", round(dm, 3))
res2 = json.loads((ROOT / "research/narrative-2026-11/jev-results.json").read_text())
res2["partial_tone_f21_given_same"] = round(float(partial), 3)
res2["cross_section_tone_f21"] = round(float(dm), 3)
(ROOT / "research/narrative-2026-11/jev-results.json").write_text(json.dumps(res2, ensure_ascii=False, indent=1))
