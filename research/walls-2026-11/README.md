# walls-2026-11 — do volume / VWAP / option walls hold on Positions-type stocks? (local research)

Stocks: the swing screener's selection pool (where 本命 / 次の候補 come from), 2025-11 .. 2026-10:
45 stocks, 359 looks (one per stock every 10+ sessions). Option walls: the site's own record
(track-record/option-layout.json, 2026-10-02 .. 11-27, all listed roles). Rules in `study.py` docstring.
Test: first touch within 20 sessions (10 for options); held = no close beyond the level by 1% that day and the
next 5. Compared with a placebo level at a distance drawn from other looks (same kind and side).

Held after the first touch, wall vs placebo (touched cases):
- volume node below 18% vs 28%; above 25% vs 21% (28 cases)
- POC below 16% vs 14%
- AVWAP from the 52-week high: below 12% vs 23%, above 17% vs 30%
- AVWAP from the 60-session low (below) 26% vs 26%; from the last earnings day (below) 27% vs 29%
- option call wall above 37% vs 30% (130 cases); put wall below 12% vs 13%; gamma flip below 11% vs 11%
None beats its placebo beyond two standard errors, and no kind is ahead in both halves of the year.
Leaders break levels easily: resistance held about a quarter to a third of the time, support even less.
Same picture as minervini-2026-11 (volume profile / AVWAP rank IC < 0.02). Not kept; not added to the site.
