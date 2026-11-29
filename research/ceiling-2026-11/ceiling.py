"""Ceiling tests: how much better could perfect entry timing, perfect ranking or perfect exits be?
Research engine of adds-2026-10 (6 slots, 1/6, adds at +10/+20% up to 40%, -8% stop, close under the 21-EMA of lows),
本命 with today's extra conditions (UD < 1.4, close >= 2x the 52-week low), 2015-01 .. 2026-08, stocks only and
with the idle-money QQQ switch. Perfect = with hindsight; these are upper bounds, not rules."""
import numpy as np, pandas as pd
C = pd.read_pickle('w_close.pkl'); O = pd.read_pickle('w_open.pkl'); Lw = pd.read_pickle('w_low.pkl'); V = pd.read_pickle('w_volume.pkl')
EL = Lw.ewm(span=21, adjust=False).mean()
q = pd.read_csv('bars/QQQ.csv', parse_dates=['date']).set_index('date').close.reindex(C.index)
reg = (q > q.rolling(200).mean())
sig = pd.read_pickle('honmei.pkl')
chg = C.pct_change(fill_method=None)
ud = V.where(chg > 0).rolling(50, min_periods=15).mean() / V.where(chg < 0).rolling(50, min_periods=15).mean()
low252 = Lw.rolling(252, min_periods=200).min()
dates = C.index; pos_of = {d: i for i, d in enumerate(dates)}; col = {t: j for j, t in enumerate(C.columns)}
Cn, Ln, En = C.to_numpy(float), Lw.to_numpy(float), EL.to_numpy(float)
udn, lown = ud.to_numpy(float), low252.to_numpy(float)
sig = sig[[udn[pos_of[d], col[t]] < 1.4 and Cn[pos_of[d], col[t]] >= 2 * lown[pos_of[d], col[t]] for d, t in zip(sig.date, sig.ticker)]].copy()
print('本命 (today rules)', len(sig))
n = len(dates)
def fwd(i, j, h):
    k = min(i + h, n - 1)
    return Cn[k, j] / Cn[i, j] - 1 if np.isfinite(Cn[k, j]) and Cn[i, j] > 0 else -9
sig['f60'] = [fwd(pos_of[d], col[t], 60) for d, t in zip(sig.date, sig.ticker)]
# breakout health from the (original) signal list, as in fullrule_sim
sums = np.zeros(n); cnts = np.zeros(n)
for d, t in zip(sig.date, sig.ticker):
    i, j = pos_of[d], col[t]
    if i + 10 < n and Cn[i, j] > 0 and not np.isnan(Cn[i + 10, j]):
        sums[i] += Cn[i + 10, j] / Cn[i, j] - 1; cnts[i] += 1
cs, ck = np.cumsum(sums), np.cumsum(cnts)
def health(i):
    a, b = i - 10, i - 73
    if b < 0: return None
    k = ck[a] - ck[b]
    return None if k < 5 else (cs[a] - cs[b]) / k

def run(s, key='rs189', exit_mode='rule', qmode='none', start='2015-01-02', end='2026-08-31', asc=False):
    by_day = {d: g.sort_values(key, ascending=asc).ticker.tolist() for d, g in s.groupby('date')}
    cash, qsh, pos, eq, wins = 1.0, 0.0, {}, [], []
    idx = [i for i, d in enumerate(dates) if pd.Timestamp(start) <= d <= pd.Timestamp(end)]
    for i in idx:
        d = dates[i]; qc = q.iloc[i]
        val = lambda: cash + qsh * qc + sum(p['sh'] * (Cn[i, j] if not np.isnan(Cn[i, j]) else p['last']) for j, p in pos.items())
        for j in list(pos):
            p = pos[j]; o, l, c, e = On_[i, j], Ln[i, j], Cn[i, j], En[i, j]
            if np.isnan(c): continue
            px = o if o <= p['stop'] else p['stop'] if l <= p['stop'] else c if c < e else None
            if px is not None:
                if exit_mode == 'best': px = max(px, p['maxc'])
                wins.append(p['sh'] * px / p['inv'] - 1)
                cash += p['sh'] * px; del pos[j]; continue
            p['last'] = c; p['maxc'] = max(p['maxc'], c)
            for k, lv in enumerate((0.10, 0.20)):
                if k not in p['trig'] and round(c / p['entry'] - 1, 9) >= lv:
                    p['trig'].append(k)
                    equity = val(); room = 0.40 * equity - p['sh'] * c
                    amt = min(p['unit'], max(0.0, room), cash + qsh * qc)
                    if amt > 0:
                        take = min(cash, amt); cash -= take; qsh -= (amt - take) / qc
                        p['sh'] += amt / c; p['inv'] += amt
        if reg.iloc[i] and d in by_day:
            for t in by_day[d]:
                j = col[t]
                if j in pos: continue
                if len(pos) >= 6: break
                c = Cn[i, j]; equity = val(); unit = equity / 6; amt = min(unit, cash + qsh * qc)
                if amt <= 0: break
                take = min(cash, amt); cash -= take; qsh -= (amt - take) / qc
                pos[j] = dict(entry=c, stop=c * 0.92, sh=amt / c, inv=amt, unit=unit, trig=[], last=c, maxc=c)
        h = health(i)
        qp = 0.0 if qmode == 'none' else (0.5 if (h is None or h >= 0 or not reg.iloc[i]) else 1.0)
        idle = cash + qsh * qc; qsh = idle * qp / qc; cash = idle - qsh * qc
        eq.append(val())
    e = pd.Series(eq, index=dates[idx])
    cg = lambda x: (x.iloc[-1] / x.iloc[0]) ** (365.25 / (x.index[-1] - x.index[0]).days) - 1
    return cg(e), (e / e.cummax() - 1).min(), cg(e.loc[:'2020-12-31']), cg(e.loc['2021-01-01':]), np.mean(np.array(wins) > 0)
On_ = O.to_numpy(float)

# A. perfect entry timing: buy at the lowest close in the 5 sessions after the signal (signal day included)
best = []
for d, t, r in zip(sig.date, sig.ticker, sig.rs189):
    i, j = pos_of[d], col[t]
    w = Cn[i:min(i + 6, n), j]
    k = int(np.nanargmin(w)) if np.isfinite(w).any() else 0
    best.append((dates[i + k], t, r))
sigA = pd.DataFrame(best, columns=['date', 'ticker', 'rs189']).drop_duplicates(['date', 'ticker'])
sigA['f60'] = 0.0
# B. perfect ranking: when candidates outnumber free slots, take the ones that rise most over the next 60 sessions
fmt = lambda name, r: print(f"{name:34s} 年率 {r[0]:6.1%}  最大DD {r[1]:6.1%} | 2015-20 {r[2]:6.1%}  2021-26 {r[3]:6.1%} | 勝率 {r[4]:.0%}", flush=True)
for qm, lab in (('none', '株だけ'), ('switch', '余剰QQQ切替')):
    print(f'\n== {lab}')
    fmt('今のルール', run(sig, qmode=qm))
    fmt('A 入口が完璧（5日以内の最安値）', run(sigA, qmode=qm))
    fmt('B 選び方が完璧（60日後に伸びた順）', run(sig, key='f60', qmode=qm))
    fmt('B\' 選び方が最悪（伸びなかった順）', run(sig, key='f60', asc=True, qmode=qm))
    fmt('C 出口が完璧（保有中の最高値で売る）', run(sig, exit_mode='best', qmode=qm))
# how often is the ranking even used? days with more candidates than free slots are unknown without the run;
cnt = sig.groupby('date').size()
print('\n本命が出た日', len(cnt), '1日2件以上', int((cnt >= 2).sum()), '1日7件以上', int((cnt >= 7).sum()))
