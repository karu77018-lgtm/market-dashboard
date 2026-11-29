# allocation-2026-11 — allocation, early warnings and cash, after tax (local research)

Engine: `sim2.py` = research/record-context-2026-11/sim.py (6 slots, next-open fills, 80% stock cap, 40% per name,
15% profit protection, adds at +10/+20%) with breakout health from all 本命 and trades from today's 本命 (UD < 1.4,
2x 52-week low); idle money in the TQQQ-rule sleeve (`tq.py` = the site's scripts/tqqq_rule.py, ramp on every
session; HY proxy from Baa-10y before 2023-11). Universe: today's liquid list (1,716; survivors). 2015-01..2026-11-27.
Today's rule: 63.7% a year, max DD -40.1% (2015-20 53.0% / DD -40.1%, 2021-26 76.0% / DD -29.8%).

## 1. How early can a bad market be seen? (`detect.py`, 18 QQQ falls of 10%+ since 2011)
| flag | caught | lead before the -10% day (median sessions) | QQQ fall at the first warning | false starts / year | QQQ return when on / off (annualised) |
|---|---|---|---|---|---|
| QQQ under 200-day line | 9/18 | 2 | -9.2% | 0.8 | +33% / +16% |
| HY spread wide | 7/18 | 13 | -5.3% | 0.4 | +47% / +17% |
| SPHB/SPLV -5% in 20 days | 14/18 | 21 | -6.6% | 2.6 | +37% / +15% |
| NFCI +0.05 in 4 weeks | 8/18 | 15 | -1.7% | 0.3 | -21% / +25% |
| VIX term inverted | 13/18 | 21 | -5.6% | 2.1 | +51% / +16% |
| QQQ under 50-day line | 17/18 | 20 | -6.4% | 3.7 | +30% / +15% |
| under 40% above 50-day line | 11/18 | 21 | -6.6% | 3.0 | +30% / +17% |
| net liquidity down 13 weeks | 15/18 | 36 | -5.8% | 1.4 | +9% / +29% |
| distribution days >= 6 | 18/18 | 31 | -5.5% | 4.6 | +18% / +20% |
Most warnings come ~20 sessions earlier, but QQQ did better while they were on (rebounds): going to cash costs.
Only NFCI (and weakly net liquidity) marked worse periods.

## 2. Cash control on the whole portfolio (`overlay.py`, actions fixed in advance)
O1 sleeve capped at 25%, O2 no new stock buys, O3 both + stocks trimmed to 40%. Every flag cut CAGR with O1/O3
(SPHB/SPLV O1: 54.8%, DD -30.5%; distribution days O3: 30.4%, DD -29.9%); O2 moved little (breadth < 40%: 65.4%).
NFCI O3: 65.1%, DD -34.5%, but across 18 nearby settings (`nfci_grid.py`, 3/4/6 weeks, +0.03/0.05/0.08, 5/8-day
lag) 57.1-69.5%, median 61.4% (below the base); the 2021-26 DD (-29.8%, autumn 2026) was not touched. Not kept.

## 3. Allocation (`alloc_share.py`)
idle-money share when breakout health is good / weak: 0/100 (today) 63.7% DD -40.1%; 25/100 63.0%; 50/100 61.8%;
100/100 57.6% DD -45.4%; 0/75 56.2% DD -32.5%; 0/50 48.5% DD -29.8%; 50/50 46.9%. Stock cap 60% 58.4%, 100% 63.7%.
Today's split is the highest return; DD can only be cut by giving up return (about 7 points of CAGR per 7-8
points of DD near the top).

## 4. After tax and costs (`aftertax.py`)
63.7% -> costs (0.10%/side stocks, 0.05%/side TQQQ; turnover 6.5x + 5.4x equity a year, 0.9%/year) 62.1% ->
20.315% tax on every year's gain with 3-year loss carry-forward (upper bound) 51.9% -> both 50.7%.
FX (USD/JPY) not included.
