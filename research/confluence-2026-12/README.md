# confluence-2026-12: does stacking technical conditions help? (2026-12-28, local)

Trend template (TT), RS line at a 52-week high within 5 sessions, Weinstein stage 2, RS189 80+, within 5% of the 52-week high, up/down volume
ratio 1.2+, volume surge, volume dry-up, range contraction, 2x the 52-week low. Yahoo daily bars 2013-2026-12-24, 3,827 current listings (delisted
names missing), close >= $10, dollar volume >= $20M. Gate = QQQ over its 200-day line. Trades: next open, -8% stop, exit after a close under
the 21EMA of lows, one position per name, no adds.

- Overlap: 99% of TT names are already in stage 2, so stage 2 adds nothing to TT.
- Names meeting 0-8 conditions, 20 sessions, against all liquid names, gate on: +0.0 to +0.2 points for 4-7 conditions, +0.59 for all 8
  (about 8 names a day, 10 of 13 years). Gate off: every stack loses (-1 to -2.8), more conditions do not protect.
- As trades over all liquid names: TT + RS line + RS80 PF 1.14, with contraction 1.22, with dry-up as well 1.20.
- Inside 本命 (240 trades, PF 2.16): RS line update within 5 sessions 37 trades PF 4.80 against 1.80; within 3% of the RS line high 49 trades
  PF 4.26 against 1.81. Permutation p .07 / .20, seven features tried; 12 of the 37 come from April-May 2026. The 90% interval of the
  difference (quarters resampled) includes 0.
- Same split on seven looser versions of 本命: within 3% has the higher PF in all seven, but in one the mean is not higher; only one interval excludes 0.

Not added as a condition. Run: OHLCV pickles in `o/` (dl4.py of rsline-map-2026-12), then `s9.py`, `s10.py`, `s11.py`.
