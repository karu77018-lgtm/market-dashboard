# ceiling-2026-11 — where is room left: entry, ranking or exit? (local research, hindsight upper bounds)

Engine: adds-2026-10 research engine (6 slots, 1/6, adds at +10/+20% up to 40%, -8% stop, close under the 21-EMA of
lows; no profit-protection rule), 本命 with today's UD < 1.4 and 2x-52-week-low conditions, 2015-01 .. 2026-08,
today's liquid list. Run in a local folder with w_*.pkl and honmei.pkl (see dtc_on_honmei.py / fullrule_signals.py).
"Perfect" uses hindsight: these are ceilings, not rules.

| stocks only (QQQ switch) | CAGR | max DD | 2015-20 | 2021-26 | win rate |
|---|---|---|---|---|---|
| today's rule | 24.0% (36.0%) | -40.8% | 8.5% | 43.2% | 28% |
| A perfect entry (lowest close within 5 sessions) | 32.2% (43.5%) | -26.8% | 14.2% | 54.7% | 52% |
| B perfect ranking (most 60-day gain first) | 22.6% (35.5%) | -40.0% | 8.2% | 40.4% | 27% |
| B' worst ranking | 19.2% (30.5%) | -39.4% | 8.3% | 32.1% | 27% |
| C perfect exit price (highest close while held) | 91.2% (109.1%) | -16.4% | 40.5% | 162.0% | 67% |

- Ranking: no room. RS189 order already beats ordering by the later 60-day gain (the gain under the stops and adds is
  what counts), and the worst order costs only ~5 points; 7+ 本命 on one day happened 9 times in 12 years.
- Entry: at most ~8 points even with perfect 5-day timing; real filters remove trades (earlier studies: lower CAGR).
- Exit: the biggest gap by far (trend exits give back a lot from the peak by design). Earlier exit variants were not
  kept; the next step is to measure the give-back and test a few pre-set exit variants in both halves.
- The engine's baseline is below the Rules tab (universe, entry at the signal close, no profit protection);
  only the comparisons matter.
