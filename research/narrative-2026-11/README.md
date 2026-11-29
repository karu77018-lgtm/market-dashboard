# narrative-2026-11 — price-only narrative stages (local research)

Question: if each market story is a fixed basket (seed/narratives.json, 19 US + 10 JP, busted stories kept on
purpose), does a stage read from prices alone say anything about the next 1-6 months?

Run locally: `python fetch.py` (Yahoo, 2014-) then `python study.py`. Rules live in `scripts/narrative_stage.py`
and were fixed before the test. Outputs: `results.json` (tables by market and half), `stage-events.csv`
(every confirmed stage change 2016-2026 with the 21/63/126-session relative return afterwards).

Result (63 sessions, relative to SPY / TOPIX ETF, median and share above zero):
- 浸透 and 過熱 above the all-days average, 崩壊 below, in 2016-20 and 2021-26 and in both markets.
- 過熱 is not a warning on average (momentum continues); in the US after 2021 it is only average.
- 疑い: of ~600 entries, about half went back to 浸透, 40% to 休眠, under 10% to 崩壊.
- Inside a single story the gap is small (浸透 > 崩壊 in 17 of 29), so the stage is a way to keep a fixed view,
  not a timing rule. 崩壊 has the worst downside tail (10th percentile about -20%).
- Bias: baskets are today's picks (survivors, chosen with hindsight); mean returns are lifted by volatile
  baskets, so medians and hit rates are used.
Kept: display only on the Narrative tab, with a live stage log (track-record/narrative-stages.json).
