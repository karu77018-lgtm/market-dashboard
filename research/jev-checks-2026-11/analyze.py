"""Analyse the two Jev checks (local research).

A. Big moves: forward return vs SPY (next open -> 21 / 63 sessions) by news category.
   Categories (fixed before looking): no news (no tagged article) / news that Jev says does not explain
   the move (EV01 < 0.5) / explained and fundamental (EV01 >= 0.5 and EV02 >= 0.5) / explained, other
   corporate (EV01 >= 0.5, EV02 < 0.5). Split by direction, by half of the period, by liquidity, and for
   the theme-slot style gap-ups (gap >= +5%).
B. Doubt: story-months whose confirmed stage at month end is 疑い, split by business damage vs price-only
   worries; next 21 / 63 sessions relative return and the stage reached next (浸透 vs 崩壊).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
WORK = Path("/home/claude/narr-work")
out = {}


def summ(x: pd.DataFrame) -> dict:
    r = {"n": int(len(x))}
    for h in (21, 63):
        v = x[f"f{h}"].dropna()
        r[f"med{h}"] = round(float(v.median()), 4) if len(v) else None
        r[f"mean{h}"] = round(float(v.mean()), 4) if len(v) else None
        r[f"hit{h}"] = round(float((v > 0).mean()), 3) if len(v) else None
    return r


# ---------------------------------------------------------------- A
mv = HERE / "move-news.json"
if mv.exists():
    ev = pd.DataFrame(json.loads((HERE / "events.json").read_text())["events"])
    nw = pd.DataFrame(json.loads(mv.read_text())["rows"])
    oc = pd.read_csv(WORK / "event_outcomes.csv")
    d = ev.merge(nw, on="id", how="inner").merge(oc, on="id", how="left")

    def cat(r):
        if r["docs"] == 0:
            return "ニュースなし"
        if pd.isna(r.get("EV01_explains")):
            return "判定失敗"
        if r["EV01_explains"] < 0.5:
            return "理由にならない記事のみ"
        return "業績・事業の材料" if r["EV02_fundamental"] >= 0.5 else "その他の材料"
    d["cat"] = d.apply(cat, axis=1)
    d["half"] = np.where(d["date"] < "2025-12-01", "2024-12..2025-11", "2025-12..2026-10")
    d["liq"] = np.where(d["adv50_musd"] >= d["adv50_musd"].median(), "大きい", "小さい")
    print("A. events", len(d), d["cat"].value_counts().to_dict())
    A = {}
    for direction in ("up", "down"):
        x = d[d.direction == direction]
        A[direction] = {c: summ(g) for c, g in x.groupby("cat")}
        A[direction]["全体"] = summ(x)
        for k in ("half", "liq"):
            A[f"{direction}_by_{k}"] = {f"{a}|{c}": summ(g) for (a, c), g in x.groupby([k, "cat"]) if len(g) >= 30}
    gx = d[(d.direction == "up") & (d.gap >= 0.05)]
    A["gap_up"] = {c: summ(g) for c, g in gx.groupby("cat")}
    A["gap_up"]["全体"] = summ(gx)
    # simple two-way: news-explained (any) vs not (no news + not explaining)
    d["explained"] = d["cat"].isin(["業績・事業の材料", "その他の材料"])
    for direction in ("up", "down"):
        x = d[d.direction == direction]
        A[f"{direction}_explained_vs_not"] = {("説明あり" if k else "説明なし"): summ(g) for k, g in x.groupby("explained")}
        A[f"{direction}_explained_by_half"] = {f"{h}|{'説明あり' if k else '説明なし'}": summ(g)
                                               for (h, k), g in x.groupby(["half", "explained"])}
    out["moves"] = A
    for k in ("up", "down", "gap_up", "up_explained_vs_not", "down_explained_vs_not", "up_explained_by_half", "down_explained_by_half"):
        print(f"\n-- {k}")
        print(pd.DataFrame(A[k]).T[["n", "med21", "hit21", "med63", "hit63"]])

# ---------------------------------------------------------------- B
db = HERE / "doubt.json"
if db.exists():
    sys.path.insert(0, str(ROOT / "scripts"))
    from narrative_stage import align, basket_index, confirmed_stage, features, raw_stage
    close = pd.read_parquet(sys.argv[1] if len(sys.argv) > 1 else "/tmp/c.parquet")
    led = json.loads((ROOT / "seed/narratives.json").read_text())
    lines, stages = {}, {}
    for n in led["narratives"]:
        b = led["benchmarks"][n["market"]]
        c = align(close, b)
        f = features(basket_index(c, n["members"]), c[b])
        lines[n["id"]], stages[n["id"]] = f["rel"], confirmed_stage(raw_stage(f))
    rows = []
    for r in json.loads(db.read_text())["rows"]:
        if r.get("DB01_business_damage") is None:
            continue
        rel, st = lines[r["id"]], stages[r["id"]]
        m1 = pd.Timestamp(r["window"][1])
        idx = rel.index[rel.index <= m1]
        if not len(idx):
            continue
        pos = rel.index.get_loc(idx[-1])
        rec = {**r, "stage": st.iloc[pos]}
        for h in (21, 63):
            rec[f"f{h}"] = rel.iloc[pos + h] / rel.iloc[pos] - 1 if pos + h < len(rel) else np.nan
        nxt = [s for s in st.iloc[pos + 1:pos + 64] if s != rec["stage"]]
        rec["next"] = nxt[0] if nxt else "継続"
        rows.append(rec)
    b = pd.DataFrame(rows)
    b["kind"] = np.where(b["DB01_business_damage"] >= 0.5, "業績の傷",
                         np.where(b["DB02_price_only"] >= 0.5, "需給・割高感だけ", "どちらでもない"))
    print("\nB. story-months", len(b), "疑い", int((b.stage == "疑い").sum()))
    B = {}
    for stg in ("疑い", "浸透", "崩壊", "休眠"):
        x = b[b.stage == stg]
        B[stg] = {k: {**summ(g), "next": g["next"].value_counts().to_dict()} for k, g in x.groupby("kind")}
    B["all"] = {k: summ(g) for k, g in b.groupby("kind")}
    x = b[b.stage == "疑い"]
    B["doubt_corr"] = {"damage_f21": round(float(x["DB01_business_damage"].corr(x["f21"], method="spearman")), 3),
                       "damage_f63": round(float(x["DB01_business_damage"].corr(x["f63"], method="spearman")), 3),
                       "priceonly_f63": round(float(x["DB02_price_only"].corr(x["f63"], method="spearman")), 3)}
    out["doubt"] = B
    for k in ("疑い", "all"):
        print(f"\n-- {k}")
        print(pd.DataFrame(B[k]).T)
    print("doubt corr", B["doubt_corr"])

(HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
