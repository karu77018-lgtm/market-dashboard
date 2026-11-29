# supply-news-2026-11 — intraday reaction x company filings, 2016-2026 (local, free data only)

Data: Yahoo daily bars (2015-06 on) for today's liquid list (1,716 names, survivors only) and SEC EDGAR
submissions (8-K / 6-K acceptance time and items; free, no key). `fetch.py` -> `study.py` -> `results.json`.
Event: overnight gap >= 3% up or down on 2x volume, close >= $10, 50-day dollar volume >= $20M (point in time).
"News" = a filing accepted between the previous 16:00 ET and the 09:30 ET open (9.01-only filings ignored).
Reaction: down gap bought = close above the open; up gap sold = close below the open.
Outcome: next open entry, relative to SPY over 21 / 63 sessions. 30,999 events, 56% with a filing.

Results (63 sessions, median / share above SPY):
- Bad news bought beats bad news sold: -0.8% / 48% vs -1.5% / 46%, both halves (+0.9 vs +0.1; -1.9 vs -2.6).
  The 2-year Massive result holds in direction, but the gap is small.
- Good news sold is NOT the worst over 10 years (lags the rest in only 3 of 11 years): the 2-year result did not hold.
- The clearest pattern is the no-filing moves (Chan 2003, JFE: reversal after moves without news):
  no-filing gap down that kept falling: +1.3% / 53% (best cell, both halves and both liquidity halves);
  no-filing gap up that kept rising: -1.9% / 46%, 10th pct -28% (2021-26: -3.7%, worst cell).
  Caveat: survivors only, which flatters rebounds of falling stocks; the large-liquidity half shows the same.
- Theme-slot style gap-ups (gap +5..20%, day >= +5%, 3-15x volume, above the 50-day line; no range / theme
  filters): with a filing -1.6% / 46%, without -3.4% / 42%, 10th pct -22% vs -30%; both halves, 7 of 11 years.
- Market-level gauge (news-backed down bought share - up sold share, 10-day mean) vs QQQ: no relation
  (20-day rank corr 0.00, both halves). Display only, like the absorption / fade breadth.
Kept: nothing on the site yet. Candidates: (1) "filing or not" label on theme-slot signals, to be tested on the
real rule engine; (2) a 需給 board showing today's no-filing big moves as reversal-prone, display only.
