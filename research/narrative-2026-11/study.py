"""Does the price-only narrative stage say anything about what comes next? (local research)

For every ledger narrative and every session 2016-01-04 .. today, take the confirmed
stage and the forward relative return of the basket vs its benchmark over 21/63/126
sessions. Compare stages against the all-days average, in two halves
(2016-2020 / 2021-2026) and by market. Also counts stage changes per year
(raw vs confirmed) as the stability check.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from narrative_stage import STAGES, basket_index, confirmed_stage, features, raw_stage  # noqa: E402

close = pd.read_parquet(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/narr-work/closes.parquet")
led = json.loads((ROOT / "seed/narratives.json").read_text())
H = (21, 63, 126)
rows, changes, events = [], [], []
for n in led["narratives"]:
    bench_t = led["benchmarks"][n["market"]]
    days = close[bench_t].dropna().index
    c = close.reindex(days).ffill(limit=5)
    # do not forward-fill before a member starts trading
    for m in n["members"]:
        first = close[m].first_valid_index()
        if first is not None:
            c.loc[c.index < first, m] = np.nan
    idx = basket_index(c, n["members"])
    f = features(idx, c[bench_t])
    raw = raw_stage(f)
    conf = confirmed_stage(raw)
    rel = f["rel"]
    df = pd.DataFrame({"raw": raw, "stage": conf})
    for h in H:
        df[f"f{h}"] = rel.shift(-h) / rel - 1
    df = df[df.index >= "2016-01-04"]
    df["id"], df["market"] = n["id"], n["market"]
    rows.append(df)
    yrs = (df.index[-1] - df.index[0]).days / 365.25
    rc = (df["raw"] != df["raw"].shift()).sum() - 1
    cc = (df["stage"] != df["stage"].shift()).sum() - 1
    changes.append({"id": n["id"], "raw_per_year": rc / yrs, "confirmed_per_year": cc / yrs})
    ent = df[(df["stage"] != df["stage"].shift())].iloc[1:]
    for d, r in ent.iterrows():
        events.append({"date": d.strftime("%Y-%m-%d"), "id": n["id"], "market": n["market"], "stage": r["stage"],
                       **{f"f{h}": (None if pd.isna(r[f"f{h}"]) else round(float(r[f"f{h}"]), 4)) for h in H}})

all_ = pd.concat(rows)
all_["half"] = np.where(all_.index < "2021-01-01", "2016-20", "2021-26")


def table(d: pd.DataFrame) -> pd.DataFrame:
    out = {}
    for st in STAGES:
        s = d[d["stage"] == st]
        r = {"share": len(s) / max(len(d), 1)}
        for h in H:
            x = s[f"f{h}"].dropna()
            r[f"mean{h}"] = x.mean()
            r[f"med{h}"] = x.median()
            r[f"hit{h}"] = (x > 0).mean()
        out[st] = r
    base = {"share": 1.0}
    for h in H:
        x = d[f"f{h}"].dropna()
        base[f"mean{h}"], base[f"med{h}"], base[f"hit{h}"] = x.mean(), x.median(), (x > 0).mean()
    out["全日"] = base
    return pd.DataFrame(out).T


pd.set_option("display.width", 200)
fmt = lambda t: t[["share", "mean21", "med63", "mean63", "hit63", "mean126", "hit126"]].round(3)
result = {}
for name, d in [("ALL", all_), ("US", all_[all_.market == "US"]), ("JP", all_[all_.market == "JP"]),
                ("ALL 2016-20", all_[all_.half == "2016-20"]), ("ALL 2021-26", all_[all_.half == "2021-26"]),
                ("US 2016-20", all_[(all_.market == "US") & (all_.half == "2016-20")]),
                ("US 2021-26", all_[(all_.market == "US") & (all_.half == "2021-26")]),
                ("JP 2016-20", all_[(all_.market == "JP") & (all_.half == "2016-20")]),
                ("JP 2021-26", all_[(all_.market == "JP") & (all_.half == "2021-26")])]:
    t = table(d)
    print("\n==", name, "rows", len(d))
    print(fmt(t))
    result[name] = json.loads(t.round(4).to_json(orient="index"))

# per-narrative check: is 浸透 better than 崩壊 for 63d inside each narrative?
pn = []
for nid, d in all_.groupby("id"):
    a = d[d.stage == "浸透"]["f63"].mean()
    b = d[d.stage == "崩壊"]["f63"].mean()
    h = d[d.stage == "過熱"]["f63"].mean()
    q = d[d.stage == "疑い"]["f63"].mean()
    e = d[d.stage == "芽生え"]["f63"].mean()
    pn.append({"id": nid, "emerging": e, "accepted": a, "hot": h, "doubt": q, "broken": b})
pn = pd.DataFrame(pn).set_index("id")
print("\n== per narrative mean f63")
print(pn.round(3))
ch = pd.DataFrame(changes).set_index("id")
print("\n== stage changes per year (raw vs confirmed): median", ch.median().round(1).to_dict())

# transitions after doubt: what follows within 63 sessions
trans = {}
for nid, d in all_.groupby("id"):
    s = d["stage"]
    prev = s.shift()
    for i in np.where((s == "疑い") & (prev != "疑い"))[0]:
        nxt = s.iloc[i + 1:i + 64]
        later = [x for x in nxt if x != "疑い"]
        k = later[0] if later else "疑い継続"
        trans[k] = trans.get(k, 0) + 1
print("\n== after entering 疑い, next stage:", trans)

outdir = ROOT / "research/narrative-2026-11"
(outdir / "results.json").write_text(json.dumps({
    "generated": pd.Timestamp.today().strftime("%Y-%m-%d"),
    "period": [str(all_.index.min().date()), str(all_.index.max().date())],
    "tables": result,
    "per_narrative_f63": json.loads(pn.round(4).to_json(orient="index")),
    "changes_per_year": json.loads(ch.round(2).to_json(orient="index")),
    "after_doubt": trans,
}, ensure_ascii=False, indent=1))
pd.DataFrame(events).to_csv(outdir / "stage-events.csv", index=False)
print("events", len(events))

# tails and per-narrative consistency (added after the first look; no rule changed)
tail = all_.groupby("stage")["f63"].quantile([0.1, 0.9]).unstack().round(3)
print("\n== f63 10th/90th percentile by stage\n", tail)
ok = (pn["accepted"] > pn["broken"]).sum()
print("narratives where 浸透 > 崩壊 (f63 mean):", ok, "/", len(pn))
med = all_.groupby(["id", "stage"])["f63"].median().unstack()
print("narratives where 浸透 > 崩壊 (f63 median):", (med["浸透"] > med["崩壊"]).sum(), "/", len(med))
print("narratives where 過熱 > 浸透 (f63 median):", (med["過熱"] > med["浸透"]).sum(), "/", med["過熱"].notna().sum())
res = json.loads((outdir / "results.json").read_text())
res["f63_tails"] = json.loads(tail.to_json(orient="index"))
res["consistency"] = {"accepted_gt_broken_mean": int(ok), "accepted_gt_broken_median": int((med["浸透"] > med["崩壊"]).sum()),
                      "hot_gt_accepted_median": int((med["過熱"] > med["浸透"]).sum()), "narratives": int(len(pn))}
(outdir / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
