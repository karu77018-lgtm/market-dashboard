# survivorship-2026-11 — do missing delisted names flatter 本命? (one-off Actions run, owner-approved 2026-11-29)

`run.py` rebuilt 本命 from Massive grouped daily bars (every US stock that traded each day, delisted ones included;
2024-11 onward, so signals 2025-10-27..2026-10-15) and marked each signal "survivor" if the ticker is in today's
chart-data list. "Not a survivor" = delisted, acquired, renamed or dropped out of today's liquid list.
The workflow was deleted after the run; only derived counts/returns are kept (`results.json`).

| today's rule (UD < 1.4, 2x low) | n | 20-day mean / median | 60-day mean / median |
|---|---|---|---|
| in today's list | 214 | +5.5% / +6.4% | +15.4% / +8.7% (n 171) |
| missing today | 41 (16%) | +12.6% / +8.3% | +7.0% / -3.4% |
| all signals, missing today | 54 of 287 | +9.5% / +2.7% | +4.5% / -3.3% |

One signal in six is a name the local research universe cannot see. They did fine for 20 days (some were bought
out) but worse over 60 days (median -3.4% vs +8.7%). Mixed in, the 60-day mean drops from 15.4% to about 14.1%.
With the -8% stop and the 21-EMA exit most of that downside is cut, so the backtest CAGR (63.7%) is somewhat
flattered, by a few points rather than tens; it cannot be sized exactly without bars (not stored). One year only.
