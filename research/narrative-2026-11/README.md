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

## Jev news tone (jev-narrative-v1, shadow)
`scripts/jev_narrative.py` asks Jev four yes/no questions (strengthen / weaken / crowded / main topic) about each
story's headlines (Google News RSS; only counts, a title hash and probabilities are kept).
- daily: runs in refresh-jev-shadow.yml after the live shadow -> data/jev-narrative.json -> Narrative tab column.
- backfill: run once on 2026-11-29 through a one-off GitHub Actions workflow approved by the owner (the key
  lives only in GitHub Secrets; the workflow was deleted afterwards). 721 of 725 story-months evaluated
  (2024-11 .. 2026-11). `jev_study.py` -> `jev-results.json`.
  - Jev reads the month: tone (support - weaken) vs the same month's relative return, rank corr +0.28.
  - Leads a little: tone vs the next 21 sessions +0.09 (both year blocks +0.09 / +0.10), 63 sessions +0.05.
    Strong-tone third beat the market over 21 sessions 54% of the time, weak third 47% (medians +1.0% / -0.6%).
    It survives removing the month's own move (partial +0.08) and comparing stories within the same month (+0.08).
  - Crowded question: no information (corr about 0). Inside a stage the split is mixed (helps in 浸透, not in 疑い).
  - Verdict: kept as a shadow column only (weak, two years, stories overlap in time); never sets a stage.
- Headline coverage check (2026-11-29): with short queries every story returned 6-20 headlines in both test months
  (2025-03, 2026-10); the first long queries left AI power and cyber with no headlines in half the months.
