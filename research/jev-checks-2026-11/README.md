# jev-checks-2026-11 — two tests of better Jev uses (one-off run on Actions, owner-approved 2026-11-29)

Run: `make_events.py` (local: events.json inputs, outcomes kept locally) -> workflow `jev-checks.yml`
(deleted after the run) ran `run_jev.py events|doubt` with the keys in Secrets -> `analyze.py` -> `results.json`.

## A. Big moves with and without news (idea from Chan 2003, JFE: drift after news, reversal after no-news moves)
4,396 one-day moves of +-7% on 2.5x volume, 2024-12 .. 2026-10, today's liquid list (survivors only).
Massive news tagged with the ticker from the previous close to the event close; Jev (masked) judged whether
it explains the move and whether it is business news.
- 73% of the moves had no tagged article: the free Massive feed covers too little, so "no news" mostly means
  "not in the feed", not "no reason". This alone makes the test weak.
- Up moves: the opposite of the idea. Explained by news: 63-session median vs SPY -3.7% (41% above SPY);
  not explained -1.7% (46%); same order in both years. Business news vs other news did not help either.
- Down moves: explained ones did slightly better than unexplained (-0.6% vs -1.9%), driven by the second year.
- Gap-ups (+5% open, the theme-slot style) as a whole: -2.8% median, 44% above SPY over 63 sessions
  (no other theme-slot filters applied, so not a test of that rule).
Verdict: not kept.

## B. What is the doubt about? (疑い split by business damage vs price-only worries)
29 stories x 25 months of headlines; 90 story-months ended in 疑い (18 business damage, 43 price-only).
- Next stage fits the idea: price-only doubt went back to 浸透 21 of 43, to 崩壊 1; business-damage doubt
  went to 浸透 5 of 18, to 崩壊 3.
- Returns do not: business damage +3.0% vs price-only -2.6% over 21 sessions (medians).
Verdict: inconclusive (too few cases). Could be extended with Google News back to 2016 (~400 doubt months).
