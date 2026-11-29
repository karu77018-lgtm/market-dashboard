# forced-flows-2026-11 — flows someone has to trade (local research, free data)

1. Leveraged ETF rebalancing (`levetf.py`, Yahoo hourly 2024-01 .. 2026-11). Size at today's AUM: about $2.45bn
   per 1% move for the Nasdaq-100 funds, $1.74bn for semis, $0.99bn for the S&P 500 funds. No late push:
   corr(return to 15:30, last half hour) -0.04 / -0.01 / -0.06 (QQQ / SOXX / SPY). Overnight: after big down
   days the next open rebounded in 2025-06..2026-11 (+21 / +75 / +34 bp) but not in 2024-01..2025-05, and the
   effect does not scale with the rebalance size. Not kept.
2. Dealer gamma: no free history. The site already records QQQ / TQQQ / SOXL walls daily
   (track-record/etf-walls.json, from 2026-11-06) for the weekly study. Nothing to test yet.
3. S&P 500 additions (`index_qe.py`, 169 names added 2016-2026 that are still members): from the effective date
   +60 sessions median -1.4% vs SPY (47% above); 2021-26 run-up of +1.7% in the 5 sessions before, then -2.7%.
   Small and weak. Quarter-end rebalancing (SPY after a strong stock-vs-bond quarter, 91 quarters): nothing.
4. Short interest (`short_interest.py`, FINRA consolidated API, 2020-01 .. 2026-11, 1,716 names): in trend-template
   stocks, the top fifth by days to cover did worse over 63 sessions in both halves (2020-22 -1.6% vs -0.8% for the
   bottom fifth; 2023-26 -2.6% vs -1.1%; above SPY 43-46% vs 47%). No squeeze bonus. Change in the short position:
   nothing. Candidate: test "high days to cover" on the real 本命 trades before showing it.
5. Margin debt: already on the site (Market tab, 過熱チェック: year-on-year +37% and CAPE 40.6 today; both together
   in 10 past cases, 6 fell a further 10%+), from decline-anatomy-2026-11.
