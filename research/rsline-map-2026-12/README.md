# rsline-map-2026-12: do new highs of the RS line (close / SPY) point at the next leaders? (2026-12-28, local)

Yahoo daily closes 2013-2026-12-24 (dividend adjusted), 3,827 current listings; liquid = close >= $10, 50-day dollar volume >= $20M,
a year of history. Delisted names are missing and sectors are today's labels, so levels are flattered; dates (every 5th session) overlap.
Update = RS line at its 252-session high within 5 sessions.

| question | result |
|---|---|
| updates while QQQ is > 10% under its high | 60 sessions later -1.1 points vs the median; 7.9% reach the top tenth (10% = chance) |
| RS line within 5% of its high on 17 correction lows | the next 120 sessions' top tenth held fewer of them than the whole list 15 of 17 times |
| sectors / industries with the most updates | no lead at 20 or 60 sessions, slightly worse in weak markets |
| share of updating names vs QQQ | rank correlation about 0 at 20 / 60 sessions |
| strong names (RS189 80+, up-trend) on 9 reopenings (QQQ back over its 200-day line) | updated within 40 sessions +1.0 points at 20 sessions, not updated -1.4; 60 sessions mixed; only 9 events |
| RS percentile inside the updating names, top minus bottom third, 60 sessions | mean +0.7 to +1.2 points for 21 / 63 / 126 / 189 / 252 sessions, about 0 in 2014-19, median negative, negative while the gate is off; top tenth 15-17% vs 5-7% |
| combining periods (average, all >= 80) or acceleration (21 or 63 minus 189) | no better than one period |

Shown as a map in the 青の地図 tab (`scripts/rsline_map.py`); no rule changed. Reopenings are followed live in `track-record/rsline-reopen.json`.
Run: `base.py` needs price pickles in `p/`; then `study.py` (groups), `s2.py` (lows, market, sectors), `s3.py` (reopenings), `s4.py` (RS periods).

## With the market gate (2026-12-28, `s5.py`-`s8.py`)

| question | result |
|---|---|
| updating names minus the whole list, 20 sessions | first 60 sessions over the 200-day line +0.7 points (8 of 9 years); later 0.0; first 20 under it -0.2; after that -1.9 (0 of 5 years). At 60 sessions the two "over" groups are alike |
| update share of attacking minus defensive sectors, thirds | QQQ -8% within 60 sessions: 13% / 25% / 35% of days (attack / middle / defence). Same direction in both halves, on SPY, with other sector sets, expanding cuts and over the 200-day line alone; block bootstrap of the difference -35 to -5 points |
| the same next to distance from the high, volatility, breadth | extra effect uncertain (90% interval of the coefficient touches 0); returns not separated in a stable way |
| RSライン先行 definition, one trade per name, no adds | gate on PF 1.87 (438), off 0.63 (268). 50-day line, breadth and the balance do not explain the 8 live losses; about 1 in 10 runs of 8 trades had no winner |

Shown as 地合いとの関係 (display only).
