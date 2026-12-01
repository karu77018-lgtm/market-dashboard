# SOXL buy timing (2026-12-02, research only)

Not part of any rule or allocation (the SOXL leverage sleeve stays archived). Shown on the Rules tab as
section 10 (`scripts/rules_tab.py::_soxl_memo`).

Method: TradingView Pine studies run on AMEX:SOXL daily (2010-12 .. 2026-12-01). Entry = next session's open
after the signal; the same signal is counted again only after 20 sessions. Forward returns are SOXL close
120 / 250 sessions later (medians), win = share above the entry; drawdown = median lowest low within 60 sessions.
Narrative inputs (TradingView `request.financial`, quarterly): capex YoY = mean of MSFT/GOOGL/AMZN/META
CAPITAL_EXPENDITURES vs ~252 sessions earlier; revenue YoY = mean of NVDA/AVGO/AMAT/MU TOTAL_REVENUE.
ISM PMI (`request.economic("US","MPMI")`) returned no data and is untested.

- `vwap189.pine`: 189-day VWAP break / -15% / -30% / reclaim.
- `signals.pine`: 12 price / VIX / credit signals.
- `narrative.pine`: signals x capex, revenue, 10-year yield.

Kept as the memo's decision: (1) probe 1/3 on a VIX bottom tick (VIX high >= 30, then the VIX-high WMA5 crosses
under WMA10) with SOXX <= -30% from its 52-week high and capex YoY > +20%; (2) the rest on a SOXX 200-day
reclaim (after 20+ sessions below) with capex YoY > +20%, or a SOXL 189-day VWAP reclaim.
Do not buy a FTD alone while chip revenue YoY > +10% (median -26% after 120 sessions, n=12).
Small samples (4-5 events for the best combinations); 2010-26 was a long semiconductor bull market.
