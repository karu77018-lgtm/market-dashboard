"""Exit study on the research engine (2015-01 .. 2026-08, 本命 with today's conditions). Local research.
Step 1 (diagnostic): per trade under today's exit, peak gain, final gain, give-back from the peak, days from peak to exit.
Step 2 (variants fixed before seeing any result):
  V0  today's engine exit: -8% stop, close under the 21-EMA of lows
  V0p V0 + the site's profit protection (close 15% under the highest close since the buy)   <- closest to the live rule
  V1  V0p, but after the second add (+20%) the protection tightens to 10%
  V2  V0p, but after the second add the trailing line becomes the 10-EMA of lows
  V3  V0p + sell a third of the position at +40% (once), the rest by the rule
Adopt only if better in both 2015-20 and 2021-26 without a deeper max DD."""
import numpy as np, pandas as pd
exec(open('ceiling.py').read().split("# A. perfect entry timing")[0].replace("def run(", "def _unused_run("))
E10 = Lw.ewm(span=10, adjust=False).mean().to_numpy(float)

def run(s, variant='V0', qmode='none', start='2015-01-02', end='2026-08-31', log=None):
    by_day = {d: g.sort_values('rs189', ascending=False).ticker.tolist() for d, g in s.groupby('date')}
    cash, qsh, pos, eq = 1.0, 0.0, {}, []
    idx = [i for i, d in enumerate(dates) if pd.Timestamp(start) <= d <= pd.Timestamp(end)]
    for i in idx:
        d = dates[i]; qc = q.iloc[i]
        val = lambda: cash + qsh * qc + sum(p['sh'] * (Cn[i, j] if not np.isnan(Cn[i, j]) else p['last']) for j, p in pos.items())
        for j in list(pos):
            p = pos[j]; o, l, c = On_[i, j], Ln[i, j], Cn[i, j]
            if np.isnan(c): continue
            line = En[i, j]
            prot = None
            if variant != 'V0':
                pct = 0.10 if (variant == 'V1' and len(p['trig']) >= 2) else 0.15
                prot = p['maxc'] * (1 - pct)
                if variant == 'V2' and len(p['trig']) >= 2:
                    line = E10[i, j]
            px = o if o <= p['stop'] else p['stop'] if l <= p['stop'] else c if (c < line or (prot is not None and c < prot)) else None
            if px is not None:
                if log is not None:
                    log.append({'t': C.columns[j], 'entry_d': p['d0'], 'exit_d': d, 'entry': p['entry'], 'peak': p['maxc'], 'exit': px,
                                'peak_d': p['peak_d'], 'adds': len(p['trig'])})
                cash += p['sh'] * px; del pos[j]; continue
            p['last'] = c
            if c > p['maxc']: p['maxc'], p['peak_d'] = c, d
            if variant == 'V3' and not p['took'] and c / p['entry'] - 1 >= 0.40:
                sell = p['sh'] / 3; cash += sell * c; p['sh'] -= sell; p['took'] = True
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
                pos[j] = dict(entry=c, stop=c * 0.92, sh=amt / c, inv=amt, unit=unit, trig=[], last=c, maxc=c, d0=d, peak_d=d, took=False)
        h = health(i)
        qp = 0.0 if qmode == 'none' else (0.5 if (h is None or h >= 0 or not reg.iloc[i]) else 1.0)
        idle = cash + qsh * qc; qsh = idle * qp / qc; cash = idle - qsh * qc
        eq.append(val())
    e = pd.Series(eq, index=dates[idx])
    cg = lambda x: (x.iloc[-1] / x.iloc[0]) ** (365.25 / (x.index[-1] - x.index[0]).days) - 1
    return cg(e), (e / e.cummax() - 1).min(), cg(e.loc[:'2020-12-31']), cg(e.loc['2021-01-01':]), (e.loc[:'2020-12-31'] / e.loc[:'2020-12-31'].cummax() - 1).min(), (e.loc['2021-01-01':] / e.loc['2021-01-01':].cummax() - 1).min()

# Step 1: diagnostic on V0p (closest to the live rule)
log = []; run(sig, 'V0p', log=log)
t = pd.DataFrame(log)
t['peak_gain'] = t.peak / t.entry - 1; t['final'] = t.exit / t.entry - 1; t['giveback'] = 1 - t.exit / t.peak
t['days_peak_to_exit'] = [dates.get_loc(b) - dates.get_loc(a) for a, b in zip(t.peak_d, t.exit_d)]
t['hold'] = [dates.get_loc(b) - dates.get_loc(a) for a, b in zip(t.entry_d, t.exit_d)]
t['band'] = pd.cut(t.peak_gain, [-1, 0.10, 0.20, 0.40, 1.0, 99], labels=['<10%', '10-20%', '20-40%', '40-100%', '100%+'])
print('trades', len(t))
print(t.groupby('band', observed=True).agg(n=('final', 'size'), peak=('peak_gain', 'median'), final=('final', 'median'),
      giveback=('giveback', 'median'), days_after_peak=('days_peak_to_exit', 'median'), hold=('hold', 'median')).round(3))
big = t[t.peak_gain >= 0.20]
print(f'peak >= +20%: {len(big)} trades; kept {((big.final) / big.peak_gain).median():.0%} of the peak gain (median); '
      f'give-back from peak median {big.giveback.median():.1%}, 75th pct {big.giveback.quantile(.75):.1%}')
fmt = lambda name, r: print(f"{name:44s} 年率 {r[0]:6.1%} DD {r[1]:6.1%} | 2015-20 {r[2]:6.1%} (DD {r[4]:6.1%}) | 2021-26 {r[3]:6.1%} (DD {r[5]:6.1%})", flush=True)
for qm, lab in (('none', '株だけ'), ('switch', '余剰QQQ切替')):
    print(f'\n== {lab}')
    for v, name in (('V0', 'V0 エンジンの出口（-8%・安値21EMA割れ）'), ('V0p', 'V0p ＋利益保護 最高値-15%（今のルール）'),
                    ('V1', 'V1 2回買い増し後は 最高値-10%'), ('V2', 'V2 2回買い増し後は 安値10EMA割れ'),
                    ('V3', 'V3 +40%で1/3を利確')):
        fmt(name, run(sig, v, qmode=qm))
