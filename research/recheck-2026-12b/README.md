# recheck-2026-12b — 青の地図, the yield mark and NFCI as known at the time (2026-12-22, local research)

Run locally only. Engine, panel and accounting of `recheck-2026-12` (2015-01..2026-12-21, next-open fills, today's
listings only, before taxes and fees); weekly SAR with the 2026-12-22 holiday-week rule (本命 unchanged: 820 of 820).

## 1. 青の地図 and the index colours as a condition: nothing kept (about 300 variants)

Today 69.5% / -39.7%. Sleeve off while few names turn 青 (10 sessions, lowest 20% of three years): 71.3% / -26.7%, but
64.0% / -39.7% without the three stretches that helped most (8 sessions in 2015-08 decide the drawdown). Sleeve off
while the 青 share is high and rising: 73.3% / -37.9%, 67.0% a day late, 65.8% without the best three. Holding the sleeve
by the QQQ colour 52.7%. As a filter on 本命, as an order of 本命 or as a stop on new buys: no gain in both halves.

## 2. No new buys on 高値圏 or a fast rise in yields (recorded on the site, not applied)

Yield mark: 20-session change of ^TNX in the top 20% of its last 756 sessions.

| no new buys | a year | stocks alone | win rate | a day late | without the best 3 stretches |
|---|---|---|---|---|---|
| today | 69.5% | 23.4% / -26.9% | 30% | | |
| within 1% of the high | 71.7% | 25.1% / -18.7% | 38% | 71.6% | 69.6% |
| yields | 71.3% | 25.3% / -20.7% | 34% | 70.9% | 69.6% |
| either | 74.0% | 26.8% / -16.5% | 46% | 72.6% | 70.6% |

12 nearby settings 70.6-74.5%. The account's max DD stays -39.7%. Weak points: 2015-20 +1.3 points only, 2017 84 -> 65%,
new buys stop on 53% of the days the gate allows them, one of more than a thousand variants tried.

## 3. NFCI with the values published at the time (`nfci_vintage.py`)

NFCI is re-estimated every week, so today's series knows later weeks. ALFRED vintages exist from 2011-06.

- Phase check, +5% bounces of the Nasdaq-100 since 2011-06: not tightening 7/10 real, tightening 12/27 (revised series 3/5
  and 16/32; the sign differs in 7 of 37). +10%: 5/6 and 8/11. Before 2011-06 it cannot be checked. The big number no
  longer uses NFCI; the sign stays as a supporting line with these counts.
- Lead alert (+0.05 in four weeks, gate off within 40 sessions): 2014-19 2/12 (any day 14%), 2020-26 3/4. The published
  60% / 75% came from the revised series. The overlap mark is 3/9 and 4/12 (without NFCI 2/5 and 4/12).
  `seed/lead-alerts.json` now keeps the change as known on each day (`nfci4`).
