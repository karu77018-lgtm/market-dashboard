# recheck-2026-12 — site audit, the max DD on the Rules tab, and new combinations (2026-12-22, local research)

Run locally only (never on GitHub Actions). Today's 3,821 listings (Yahoo daily bars 2013-01..2026-12-21), survivors
only; next-open fills; no fees or taxes unless stated. Order: `prep.py` (panel) -> `sig.py` (本命 with the dashboard's
own code; today's rule = UD < 1.4 and 2x the 52-week low; breakout health from all signals) -> `fund.py` (TQQQ rule:
60-copy average, 25%-a-session ramp; synthetic TQQQ before 2010) -> `base.py` / `eng.py` (the `allocation-2026-11`
engine with options; identical to it at default settings).

## 1. Max drawdown of today's rule

| | a year | max DD | 2015-20 | 2021-26 |
|---|---|---|---|---|
| today's rule | 69.5% | **-39.7%** | 60.3% / -39.7% | 80.4% / -26.7% |
| stocks only | 23.4% | -26.9% | 6.3% / -20.7% | 43.8% / -18.5% |
| sleeve only (no stocks) | 42.5% | -39.3% | | |
| fees 0.1% / 0.05% a side | 68.3% | -39.7% | | |

The Rules tab said 73.2% / -30.0% (10/30 calculation). `allocation-2026-11` had already read -40.1%. Moving every
breakout-health setting by +-25% (`hl.py`, `stack.py`, 60 copies): median 66.0% a year, max DD -40.8%, and only 3% of
the copies stay inside -30%. The fall is 2015-03..09, all in the TQQQ sleeve. No stock rule below changes it.

## 2. Too few signals

Breakout health needs 5 signals in 63 sessions (2.4% of days since 2015 have fewer). The site then used the 好調
share (0%); the studies kept the last state. Site's way 67.6%, last state 69.5% (max DD the same). Fixed 2026-12-22.

## 3. Combinations

- Rule settings (~50): stops 5-15%, exit EMA 10-50, trail 8-25%, adds, 4-8 names, sizes by breakout health, no new
  buys while 好調 or 不調: today's values sit on a plateau (68-71%) or beat the change.
- Breakout health averaged over 60 or 200 jittered copies as a sliding share: 66-67%, max DD -36..-38%. Not kept.
- 45 features x 2 sides x 4 cuts = 360 filters on 本命 (`scan.py`) against random drops of the same share. Rank
  correlation of the two halves 0.37; the best tenth of 2015-20 was below average in 2021-26. ADR >= 4% and "largest
  one-day rise >= 14%" looked good on today's 本命 but reversed on the signals the UD / 2x rules drop (`oos.py`).
- Stock cap 100% instead of 80%: 72.9%, but stocks-only max DD -30.2% and better in only 4 of 6 years. Not kept.
- Idle cash at Fed funds - 0.4%: 70.9%.

**Candidate (recorded on the site, not applied): no new buys when QQQ closes within 1% of its 52-week closing high.**
71.7% (60.6 / 84.9), stocks only 25.1% / -18.7%, trades 172 -> 123, win rate 30 -> 38%, better in all 60 jittered
copies and above 98% of time-shifted copies of the same mask (`shift.py`). Cuts 0.5-2.5% are 69.8-76.3%, 3% 67.4%,
4% 52.2%. Weak points: 2015-20 +0.3 points, 2017 -11 points (log), about 400 variations looked at, and 40% of the
days above the 200-day line would be blocked. Shown as 高値圏の目印 (`scripts/high_zone.py`).

## 4. Data faults found in the page (fixed 2026-12-22)

- The generator discarded a day whose open lay outside the high/low and carried the previous day forward: 123 names
  on 2026-12-21, 14-86 liquid names on every session since 11-19.
- The split guard (>150% in a day) dropped real movers for 200 days. Dollar volume on the jump day against the median
  of the 50 days before: unadjusted splits 3-9x, news 39x and up; the line is 20x.
- 転換初動リーダーボード printed the 63-day RS as RS189.
