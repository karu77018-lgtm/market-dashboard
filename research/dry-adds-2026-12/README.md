# Adds on a dry pullback after the breakout vs +10% / +20% (2026-12, local research)

Run locally only (never on GitHub Actions). Panel and 本命 history as `../record-context-2026-11`
(`fetch.py`, `panel.py`, `sig.py`, `tq.py`, `sim.py`; current listings, 3,804 tickers, Yahoo daily bars
2013-01..2026-12-16, delisted names missing). `side.py` fetches QQQ / TQQQ / VIX / gold for `tq.py`,
`prep_kept.py` applies the two rules kept on 2026-11-24 (UD50 >= 1.4 skipped, sleeve +25% a session at most).
Engine: `../scripts-2026-11/prod3.py` + `tp_x.py`; `dryadd.py` swaps only the add decision (same amount,
next open, at most 2 adds, 40% / 80% caps unchanged). Continuous run 2015-01-02..2026-11-13.

Replication: current production 74.2% a year (2015-20 57.2%, 2021-26 95.1%), max DD -30.4%, 10月再現 -19.4%
(`../scripts-2026-11`: 75.0% / -30.0% / -19.4%). Without the two kept rules 67.1% (README 68.0%).
"元のエンジン" and the swapped-in "今のルール" give identical numbers.

Dry pullback: close once >= entry +5% / +10%, then a close 3% / 5% under the highest close, 3-day volume / 50-day
average <= 0.6 / 0.75 / 0.9, close above the 50-day line (~10-week) and the entry. Control: same without volume.

| variant | all | 2015-20 | 2021-26 |
|---|---|---|---|
| current +10% / +20% | **74.2%** | 57.2% | 95.1% |
| dry pullback instead (12) | 67.4-71.0% | 55.9-59.2% | 80.9-87.2% |
| pullback instead, no volume (4) | 68.5-70.0% | 54.3-57.0% | 83.2-88.5% |
| dry pullback -> bounce on volume (3) | 66.3-68.7% | 56.3-57.6% | 78.7-82.2% |
| current + dry pullback, 2 adds total (12) | 72.4-76.1% | 56.4-58.7% | 90.3-97.6% |
| current + pullback, no volume (4) | 72.6-75.2% | 57.3-58.4% | 91.4-96.4% |

Max DD -30.4% and 10月再現 -19.4% in all but two (no-volume +5% / 3%: -19.7%). Full lines in `results_*.txt`.

## Not kept

- Replacing +10% / +20%: all 12 lower, by 3-7 points (2021-26 by 8-14); adds on strength put more into the
  names that keep running.
- Adding on top: better in both halves in only 2 of 12 settings (+5% / 3%, <= 0.75 and <= 0.9), 5 of 12 lower
  overall; the best (76.1%) is 0.9 points over the same pullback without the volume condition, with 1-2 extra
  adds a year.
