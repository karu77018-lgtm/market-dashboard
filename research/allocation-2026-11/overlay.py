"""Cash control on the combined portfolio: pre-set actions when a risk-off flag is on (known at the close).
  O1  TQQQ-rule sleeve capped at 25% (rest cash)          O2  no new stock buys
  O3  O1 + O2 + stocks trimmed to 40% of equity
Base: today's rule (6 slots, breakout-health share, TQQQ-rule sleeve)."""
import numpy as np, pandas as pd, sys
exec(open('sim2.py').read())
FUND = F
exec(open('flags.py').read())
FL = F; F = FUND
Fd = pd.read_pickle('tqfund.pkl')['proxy']
T = pd.read_csv('x_TQQQ.csv', parse_dates=['date']).set_index('date')
idxf = Fd.index; to, tc = T['open'].reindex(idxf).to_numpy(), T['close'].reindex(idxf).to_numpy()
def fund_capped(capmask):
    w = Fd['w'].to_numpy().copy(); cm = capmask.reindex(idxf).fillna(False).to_numpy()
    w = np.where(cm, np.minimum(w, 0.25), w)
    nav_o = np.ones(len(idxf)); nav_c = np.ones(len(idxf)); ut = 0.0; cash_ = 1.0
    for i in range(1, len(idxf)):
        no = ut * to[i] + cash_; wt = w[i - 1] if not np.isnan(w[i - 1]) else 0.0
        ut = wt * no / to[i]; cash_ = no * (1 - wt); nav_o[i] = no; nav_c[i] = ut * tc[i] + cash_
    f = pd.DataFrame({'o': nav_o, 'c': nav_c}, index=idxf).reindex(dates)
    return f['o'].to_numpy(), f['c'].to_numpy(), None
_, _, full = fund('proxy')
rule = np.where(full, 1.0, np.where(good, 0.0, 1.0))
def show(nm, e):
    a, b = stats(e, '2015', '2020'), stats(e, '2021', '2026')
    dd1 = (e['2015':'2020'] / e['2015':'2020'].cummax() - 1).min(); dd2 = (e['2021':'2026'] / e['2021':'2026'].cummax() - 1).min()
    print(f"{nm:44s} 年率 {stats(e)[0]:6.1%} DD {stats(e)[1]:6.1%} | 2015-20 {a[0]:6.1%} (DD {dd1:6.1%}) | 2021-26 {b[0]:6.1%} (DD {dd2:6.1%})", flush=True)
show('今のルール', run(rule))
names = sys.argv[1:] or list(FL)
for k in names:
    f = FL[k].reindex(dates).fillna(False)
    fa = fund_capped(FL[k])
    m = f.to_numpy(bool)
    show(f'{k} → O1 TQQQ枠25%まで', run(rule, fundarr=fa))
    show(f'{k} → O2 個別株の新規なし', run(rule, gate=m))
    show(f'{k} → O3 両方＋個別株40%まで', run(rule, fundarr=fa, gate=m, trim=np.where(m, 0.40, np.nan)))
