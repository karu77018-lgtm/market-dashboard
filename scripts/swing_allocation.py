"""Current normal-swing allocation, independent of entry/exit and sleeve rules.

2026-10-12: back to 6 names x 1/6.  The 5 x 20% change (2026-10-09) rested on a
backtest that bought at the signal-day close; with next-open fills (the only
price a reader can get, signals publish after the close) 6 x 1/6 is as good or
better in both halves of 2015-2026.

2026-10-13 (v6): stocks are capped at 80% of total assets (no new buys or adds
that would go above it; nothing is sold to get under it) and 60% of the idle
money goes to the TQQQ-rule sleeve normally (100% when breakout health is weak
and QQQ is above its 200-day line).  Next-open backtest 2015-01..2026-08:
55.0% a year, max DD -35.9% (v5: 53.4%, -36.3%), not worse in either half.

2026-10-29 (same rule id, so the running model and its ledger carry on; publications from
the 2026-10-29 session on): normal sleeve share 60% -> 50% (40-60% gave the same CAGR,
lower shares a shallower DD), 守りモード retired (no robust effect), TQQQ rule simplified
(tqqq_rule.py).  Local next-open backtest 2015-01..2026-10-28: 65.1% / max DD -41.1% (10/18
settings) -> 68.1% / -37.0%; with every TQQQ-rule parameter and the trail jittered +-25%
(40 draws) the median went 63.1% / -41.4% -> 66.9% / -37.1%.

2026-10-30 (same rule id; publications from the 2026-10-30 session on): breakout health
decides the sleeve alone -> 好調 0% (idle money stays cash), 不調 100% whatever the QQQ
200-day line (大底フル still 100%).  37 health gauges were compared and the current one
(本命 10-day mean, 63 sessions) stayed best; what changed is how it is used.  Local test
2015-01..2026-10-28, medians over neighbouring gauge settings: 67.0% / max DD -37.0% ->
70.1% / -30.0% (2015-20 51.3 -> 56.5%, 2021-26 84.7 -> 85.2%); over TQQQ-rule jitter
66.3% / -38.0% -> 72.4% / -30.0%.  Better in 93% of all 3-year windows.  A 好調 sleeve
share from 50% down to 0% kept the CAGR flat and the max DD fell steadily.
"""
RULE_ID = "swing-v6-max6-cap80-sleeve60"
PREVIOUS_RULE_IDS = ("swing-v5-max6-tqqq-sleeve",)  # same sizing; a running model continues under v6
MAX_NAMES = 6
INITIAL_WEIGHT = 1 / 6  # publications before SIZE_FROM
INITIAL_LABEL = "1/6（約16.7%）"
# 2026-12-28 (same rule id; publications from the SIZE_FROM session on): the first buy depends on QQQ at the
# signal close.  Within 2% of its 52-week closing high -> 1/12, otherwise 20%.  Everything else is unchanged.
# Local next-open study (research/entry-size-2026-12, 2015-01..2026-12-24, 0.1% a side): stocks alone
# 22.5% -> 25.5% a year, max DD -27.0 -> -23.8 (2015-20 6.1 -> 6.8, 2021-26 41.5 -> 47.6); with the sleeve
# 71.3 -> 76.2%, max DD unchanged (-39.7 -> -39.5).  Cuts 1-2.5% hold, 3% is worse than 1/6.
SIZE_FROM = "2026-12-28"
SIZE_CUT = 0.02
SIZE_LOOKBACK = 252
WEIGHT_NEAR_HIGH = 1 / 12
WEIGHT_BASE = 0.20
SIZE_LABEL = "20%（QQQが52週高値から2%以内の日は1/12＝約8.3%）"
STOCK_CAP = 0.80  # publications 2026-10-13 .. 2026-12-24
STOCK_CAP_LABEL = "80%"
# 2026-12-28, second change (same rule id; publications from DD_FROM on).  The two belong together:
#  1. 不調 and QQQ within 3% of its 52-week closing high -> 75% of the idle money in the TQQQ-rule sleeve
#     instead of 100% (大底フル days stay at 100%).
#  2. The stocks may go up to 100% of total assets (was 80%).
# Local next-open study (research/sleeve-drawdown-2026-12, 2015-01..2026-12-24, with costs): 76.0% -> 76.2% a year,
# max DD -39.5 -> -35.4 (production engine 77.2 -> 77.4%, -39.5 -> -35.3), days deeper than -20% 519 -> 164 (2015-20 62.1 -> 60.0, 2021-26 91.1 -> 94.1).
DD_FROM = "2026-12-28"
SLEEVE_NEAR_HIGH = 75
SLEEVE_NEAR_CUT = 0.03
STOCK_CAP_NOW = 1.0
STOCK_CAP_NOW_LABEL = "100%"
# 2026-12-28, third change (same rule id; closes from ADD_VC_FROM on): an add at +10% / +20% is bought only when the
# range is contracted at that close (10-day / 50-day mean of high/low-1 at or below ADD_MAX_VC, the entry rule's own
# 収縮 check).  Otherwise that add is dropped for good; the +20% add is judged on its own day.
# research/add-condition-2026-12: account 39.6 -> 40.1% a year after tax (median of 400 shifted settings), adds 73 -> 48,
# trades at -2R or worse 3.1 -> 0.4%.
ADD_VC_FROM = "2026-12-28"
ADD_MAX_VC = 0.90
# 2026-12-28, fourth change (same rule id; publications from ER_FROM on): no new buy when the next report trades within
# ER_DAYS sessions of the signal close (earnings_gate.py; adds and exits are unchanged).  research/earnings-gate-2026-12:
# account 39.4 -> 39.4% a year after tax (median of 400 shifted settings); a position bought 2-7 sessions before a
# report opened 8%+ under its entry on the report 6-13% of the time, 2-4% when bought 8+ sessions before.
ER_FROM = "2026-12-28"
ER_DAYS = 7
# 2026-12-30 (execution only; publications from DRIFT_FROM on): while the published TQQQ share is unchanged, the
# real account trades TQQQ only when it is DRIFT_BAND or more of total assets away from the target.  A changed
# share is traded at the next open as before.  research/fees-2026-12 (Rakuten fees, 5m yen, 2015-01..2026-12-29):
# aligning every day 71.2% / -32.3%, 117 orders a year -> 72.4% / -31.9%, 57 orders; better in both halves.
# The forward model (no fees) keeps aligning every day: without fees the two differ by 0.8 points a year.
DRIFT_FROM = "2026-12-30"
DRIFT_BAND = 0.10
SLEEVE_NORMAL = 0    # 2026-10-30: idle money stays cash while breakout health is 好調
SLEEVE_V6 = 60       # publications 2026-10-13 .. 2026-10-28
SLEEVE_V7 = 50       # publication 2026-10-29
SLEEVE_50_FROM = "2026-10-29"  # first publication with the 50% normal share
SLEEVE_0_FROM = "2026-10-30"   # first publication with 0% when 好調 and 100% when 不調 whatever the QQQ 200-day line
SLEEVE_WEAK = 100
SLEEVE_SHARES = (0, SLEEVE_V7, SLEEVE_V6, SLEEVE_NEAR_HIGH, SLEEVE_WEAK)  # 50 = v5 and 2026-10-29, 60 = 2026-10-13 .. 2026-10-28
EFFECTIVE_DATE = "2026-10-13"

# 2026-10-18 additions (same rule id; orders from the 2026-10-19 session on):
# 守りモード: VIX/VIX3M >= 0.95 and QQQ under its 50-day line at the close -> no new
# 本命 and the stocks are cut to 40% of equity at the next open (pro rata; not while
# the TQQQ rule's 大底フル is on).  利益保護: a close 15% under the highest close since
# entry sells at the next open.  Local test 2015-01..2026-10 (v6 + 大底フル):
# 65.8% / max DD -44.9% / yearly DD mean -25.2%, median -23.5%  ->
# 66.2% / -39.4% / -24.2%, -22.2% (2015-20 47.2 -> 47.8%, 2021-26 87.6 -> 87.6%).
GUARD_DATE = "2026-10-19"
# 2026-10-29: 守りモード retired.  Across 36 neighbouring settings (VIX/VIX3M 0.90-1.05, 20-100
# day line, cut to 20-60%) it raised the CAGR in 42% and cut the max DD in 47% -> no robust
# effect (its one gain was April 2025).  A guard flag published on or after this session is
# ignored.  利益保護 stays (it cut the max DD in 5 of 6 neighbouring trail widths).
GUARD_OFF_FROM = "2026-10-29"
GUARD_TS = 0.95
GUARD_MA = 50
GUARD_STOCK = 0.40
TRAIL = 0.15


def entry_weight(session: str | None, dist: float | None) -> float:
    """First-buy share of total equity for a 本命 published after ``session``.

    ``dist`` is QQQ's close against its highest close of the last 252 sessions (0 at the high, -0.05 = 5% under).
    Unknown -> the small size (never buy bigger on missing data)."""
    if session and str(session) < SIZE_FROM:
        return INITIAL_WEIGHT
    if dist is None or not dist < -SIZE_CUT:
        return WEIGHT_NEAR_HIGH
    return WEIGHT_BASE


def weak_share(session: str | None, dist: float | None) -> int:
    """Sleeve share while breakout health is 不調: 75% on a day QQQ closes within 3% of its 52-week closing high.

    ``dist`` as in entry_weight.  Unknown -> 100% (the share is only cut on a confirmed close, so that a missing
    price never causes a sale)."""
    if session and str(session) < DD_FROM:
        return SLEEVE_WEAK
    return SLEEVE_NEAR_HIGH if dist is not None and dist >= -SLEEVE_NEAR_CUT else SLEEVE_WEAK


def range_ratio(high, low):
    """10-day / 50-day mean of the daily range (high/low - 1): the 収縮 ratio of the swing screener."""
    r = high / low - 1
    return r.rolling(10).mean() / r.rolling(50).mean()


def add_allowed(day: str, ratio: float | None) -> bool:
    """May the add that ``day``'s close triggered be bought next morning?  An unknown ratio does not pass."""
    return str(day) < ADD_VC_FROM or (ratio is not None and ratio <= ADD_MAX_VC)


def stock_cap(session: str | None) -> float:
    """Cap on the stocks (share of equity at the open) for orders published after ``session``."""
    if session and str(session) < EFFECTIVE_DATE:
        return 1.0
    return STOCK_CAP if session and str(session) < DD_FROM else STOCK_CAP_NOW


def weight_text(w: float) -> str:
    return "1/12（約8.3%）" if abs(w - 1 / 12) < 1e-9 else "1/6（約16.7%）" if abs(w - 1 / 6) < 1e-9 else f"{w * 100:g}%"


def normal_share(session: str | None) -> int:
    """The normal TQQQ-sleeve share published for ``session`` (v5 50% / v6 60% / 2026-10-29 50%)."""
    if session and str(session) < EFFECTIVE_DATE:
        return 50
    if session and str(session) < SLEEVE_50_FROM:
        return SLEEVE_V6
    if session and str(session) < SLEEVE_0_FROM:
        return SLEEVE_V7
    return SLEEVE_NORMAL


def momentum_rule_v8(session: str | None) -> bool:
    """True for publications that use the 2026-10-30 rule (好調 0% / 不調 100% regardless of the 200-day line)."""
    return not session or str(session) >= SLEEVE_0_FROM
