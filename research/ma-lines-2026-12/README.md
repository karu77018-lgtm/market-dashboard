# ma-lines-2026-12: which moving averages and VWAPs are worth a line? (2026-12-28, local)

Data, gate and trades as in `../confluence-2026-12` (its s9 / s10 are imported). Current listings only.

- Buying above a short EMA (本命, 240 trades, close against the 9EMA): losers 70% above / 71% below, -8% stops 28% / 17%, mean +4.7 / +3.0,
  PF 2.22 / 1.96. Next open above the 9EMA: stops 31% / 12%, PF 2.19 / 2.06. Same picture for the 5EMA and on looser versions: more full
  stops, but the larger winners pay for them. Not a filter.
- Touch, then a close 1 ATR above before 1 ATR below: 8EMA, 21EMA, EMA of lows, 30-week, 150, 200-day, IPO VWAP are within about 1.5 points
  of the same line shifted by 2-6%; the 50-day / 10-week line is 1.1-1.3 points worse (RS top 20%: 2.1-2.6 worse).
- Above minus below, 60 sessions: IPO VWAP +3.3 points for names listed 1-2 years (12 of 13 years, both halves), +1.6 for 2-5 years, unstable
  after 5. Under the 30-week / 200-day line -0.3 / -0.5 against all names.

Kept in the TradingView script "MA まとめ": 21EMA, 50-day (10-week on weekly charts), 30-week (200-day on indices), IPO VWAP, 189-day VWAP on SOXL.
