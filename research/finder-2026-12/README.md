# finder-2026-12: which filters are worth offering on the 検索 tab (2026-12-30, local)

Yahoo daily bars 2013-2026-12-29, 1,954 current listings with 50-day dollar volume of about $15M+ today (no delisted names).
Trades: signal with QQQ over its 200-day line, next open, -8% stop, exit at the next open after a close under the 21EMA of
lows, one position per name, no adds, Rakuten fees 0.495% a side (no cap). Signals from 2014.

`download.py` -> `factors.py` (each condition on the trend template and on main stocks) -> `stacks.py` (combinations, opening
gaps, no $10 rule) -> `presets.py` (the five presets as on the site; quarter-block bootstrap of the mean).

| set | trades | win | mean | PF | 2014-20 / 2021-26 | years up | mean 90% |
|---|---|---|---|---|---|---|---|
| trend template | 74,632 | 24% | -0.58% | 0.79 | 0.80 / 0.77 | | |
| 21EMA pullback: TT, RS line update 20d, weekly SAR, range 0.9, -1..+5% of the 21EMA | 11,909 | 26% | -0.65% | 0.79 | 0.80 / 0.78 | 3/13 | -1.0..-0.3 |
| the same, main stocks, distribution days <= 3 | 277 | 30% | +0.99% | 1.27 | 1.52 / 1.10 | 6/13 | -1.1..+3.5 |
| main stocks (dollar volume top 5%, RS189 top 10%) | 1,479 | 25% | +0.19% | 1.05 | 1.13 / 1.01 | | |
| main, RS line within 3%, distribution days <= 3 | 560 | 33% | +2.16% | 1.49 | 1.42 / 1.53 | 9/13 | -0.2..+4.8 |
| main, update 20d, SAR, range 0.9, distribution days <= 3 | 393 | 32% | +1.97% | 1.51 | 1.20 / 1.71 | 6/13 | -0.4..+4.8 |
| surge (+30% in 20 sessions within 10) then quiet | 296 | 36% | +5.54% | 2.24 | 3.21 / 1.86 | 8/12 | +1.8..+8.8 |

- Being near the 21EMA does not help (main stocks 0.95-0.98). Stacking shapes without the main-stock filter loses after fees.
- Main stocks with 4+ distribution days: 0.83 (1.08 / 0.73). Opening gap over +3%: 0.68 on 91 trades (1.27 / 0.51); +1..3%: 1.51.
- Without the best five trades: 1.28 (RS line), 1.18 (quiet), 1.78 (surge), 0.91 (main 21EMA).
- Not changed: 本命 and every trading rule. The surge type was found earlier in a wide search; on 2000-13 it was about flat.
