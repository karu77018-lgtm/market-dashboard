# sleeve-drawdown-2026-12 — a shallower drawdown for the whole account (2026-12-26, local research)

Run locally only (never on GitHub Actions). Data, signals and engine of `../entry-size-2026-12` (its lib / eng / eng2 are
needed), with the first-buy size adopted there; sleeve weights from the site's 60-copy TQQQ rule; 0.1% a side on stocks,
0.05% on TQQQ; no taxes; today's listings only.

Adopted for publications from 2026-12-28 (`swing_allocation.weak_share`, `stock_cap`), as a pair:
1. 不調 and QQQ within 3% of its 52-week closing high -> 75% of the idle money in the sleeve instead of 100%
   (大底フル days stay at 100%).
2. The stocks may go up to 100% of total assets (was 80%).

| production engine (`prod2.py`) | a year / max DD | 2015-20 | 2021-26 | days under -20% | worst 252 sessions |
|---|---|---|---|---|---|
| before | 77.2% / -39.5% | 63.0% | 92.7% | 515 | -24.0% |
| after | 77.4% / -35.3% | 60.9% | 95.7% | 162 | -16.1% |

- Where the drawdowns come from (`dd1.py`): 2015-03..09 -39.5% (QQQ -8%) and 2019-03..08 -34.8% (QQQ -1%), i.e. a flat
  index with the sleeve in and out, not crashes.
- Yardstick: a cut in the sleeve always lowers the drawdown, so every idea had to beat simply holding a constant share of the
  sleeve at the same drawdown (x0.9 70.8% / -36.1%, x0.7 60.5% / -28.9%).
- Cuts from 1.5% to 4% with 75% and the 100% cap: 75.7-76.5%, -34.7..-37.8%; 5% 73.5%. Change 1 alone 74.1% / -35.4%.
  One day late (x0.67) -34.8%. Sleeve alone 2000-14: 18.3% / -50.2% -> 18.3% / -48.7%.
- 40 copies with breakout health, sleeve version and tickers varied: median -0.4 points a year, max DD -42 -> -38%.
  44 start dates: a year higher in 38, median DD 2.3 points shallower.
- Weak points: 2015-20 is 2 points lower, 2025-26 drawdowns a little deeper (-24 -> -26%), about ten more sleeve changes a
  year, one of about 200 variants. -30% is not reached: that needs about 70% of the sleeve at all times (60% a year).

Not kept (`dd3.py`-`dd5.py`): half after a VIX jump (3 days +25%: 76.4% / -32.5%, but the whole gain sits on 2015-08-24,
2019-08-05 and 2021-12-01 and is gone when read a day late); QQQ under its 20 / 50 / 100-day line, choppiness (efficiency
ratio), volatility caps, the sleeve's own average or drawdown as a brake, smaller 大底フル: no better than a smaller sleeve.
Using part of the sleeve in 好調 while QQQ is off its high: lower return and deeper.

Wider dollar volume as a second bucket (`wide.py`, `wide2.py`, about 45 variants): names ranked down to 100-300 earn 0-2% a
trade (本命 6.6%); buying them only in 好調 74-75% a year with the sleeve (today 76.2%); the closest one (top 150, 3 slots of
1/6, not within 2% of the high) 76.1% but -4.0 points without MRNA. Not kept.
