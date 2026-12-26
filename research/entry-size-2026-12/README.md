# entry-size-2026-12 — first-buy size by QQQ's distance from its high (2026-12-26, local research)

Run locally only (never on GitHub Actions). Today's 3,786 chart tickers with 60+ sessions (Yahoo daily bars
2013-01..2026-12-24), survivors only; next-open fills; 0.1% a side unless stated; no taxes. 本命 = today's rule
(UD < 1.4 and 2x the 52-week low). The rebuilt 本命 matched the dashboard's own code on 286 of 286 signals (200 days).
Paths inside the scripts point at the local work folder.

Adopted for publications from 2026-12-28 (`swing_allocation.entry_weight`): first buy 1/12 of total equity when QQQ
closes within 2% of its 52-week closing high, otherwise 20%. Adds repeat the same amount. Nothing else changes.

| production engine (`prod.py`), no costs | a year / max DD | 2015-20 | 2021-26 |
|---|---|---|---|
| stocks alone, 1/6 | 23.1% / -26.0% | 6.4% | 42.4% |
| stocks alone, new size | **26.7% / -23.1%** | 7.3% | 49.6% |
| with the TQQQ sleeve, 1/6 | 72.0% / -39.7% | 60.5% | 84.5% |
| with the TQQQ sleeve, new size | **77.2% / -39.5%** | 63.0% | 92.7% |

- One 本命 on its own (rule exits, no adds), by QQQ's distance from the high: 0-0.5% +2.5%, 0.5-1% +4.9%, 1-2% +0.5%,
  2-3% +12.0%, 3-5% +17.5%, 5-8% +4.9% (103 / 51 / 69 / 60 / 50 / 27 trades).
- Cuts (1/12 or 20%, with costs, stocks alone; today 22.5% / -27.0%): 1% 26.6 / -25.3, 1.5% 25.1 / -25.5,
  2% 25.5 / -23.8, 2.5% 24.6 / -22.5, **3% 21.0 / -22.5**.
- 200 time-shifted copies of the mask: median 20.9%, 95th percentile 23.3%. 60 random 80% ticker subsets: better in all.
  Leaving out one top winner at a time: +2.0 points or more overall, -0.2 at worst in 2015-20.
- Weak points: 2015-20 gains little, 2017 (84 -> 79%) and 2022 (-13.3 -> -15.6%) get worse with the sleeve, one of more
  than 150 variants, the cliff at 3%, survivors only. The account's max DD does not move (the TQQQ sleeve).

Not kept (`sweep.py`, `combo.py`, `imp1.py`, `imp2.py`, `loo.py`):

- Loosening one condition: range contraction 0.90 -> 1.00 18.7% (added trades no better than random days of the same
  year); dollar volume top 10% 19.6%; no weekly SAR 20.5% (added trades -4.2%); volume 0.90 -> 1.10 23.8% but only one
  more name a year and 2021-26 slightly lower.
- 20% first buy with a -5% stop: 25.5%, but the edge is gone without SNDK. Re-entry after winners, swapping the weakest
  name, time stops, slower or faster exits, no or later adds, size by range: no gain in both halves.

## Selection rule (`sel.py`, 60 variants on top of the new size; nothing changed)

Base 25.5% / -23.8% (stocks alone), 76.2% with the sleeve.

- Strength measure, top 10%: RS21 10.8%, RS63 15.2%, RS126 16.3%, RS150 19.8%, **RS189 25.5%**, RS220 23.8%, RS252 16.9%,
  IBD-style mix 22.0%, 126/252 average 13.9%, 189 days divided by volatility 17.4%, 52-week-low multiple 23.5%. 189 days is a
  peak between weaker neighbours, so part of its lead is luck.
- A second RS condition, a rising dollar volume, an ADR cap, a cap on the distance from the 50-day line, industry
  strength (top 50 / 30 / 20%: 17.1 / 7.6 / 5.4%): all lower. ADR floors 3-4%: about the same on fewer trades.
- Buying order (dollar volume, RS63, ADR, fresh SAR, tighter range): no difference.
- Wider dollar volume: top 75 names 26.0% / -18.9%; top 10% when dollar volume doubled in 63 sessions 26.7% / -19.8% (2015-20
  9.6%, 2021-26 46.6%); top 150 names 28.5% / -24.0% on 26 trades a year (15.7% / 42.9%). Each is lower with the sleeve
  (74.8 / 75.6 / 74.0%) and lower in 2021-26, so none passes "both halves".
