import numpy as np, pandas as pd
exec(open('flags.py').read())
H = pd.read_pickle('health.pkl') if False else None
# drawdown episodes of QQQ >= 10% from the running 52-week high, 2011-2026
peak = qc.cummax()
eps = []; i = cal.searchsorted(pd.Timestamp('2011-06-01'))
while i < len(cal):
    if qc.iloc[i] / qc.iloc[:i + 1].rolling(252, min_periods=1).max().iloc[-1] - 1 <= -0.10:
        hi_i = int(np.argmax(qc.iloc[max(0, i - 252):i + 1].to_numpy())) + max(0, i - 252)
        j = i
        while j < len(cal) and qc.iloc[j] < qc.iloc[hi_i]: j += 1
        tr = int(np.argmin(qc.iloc[i:j].to_numpy())) + i if j > i else i
        eps.append((cal[hi_i], cal[i], cal[tr], qc.iloc[tr] / qc.iloc[hi_i] - 1))
        i = j + 1
    else:
        i += 1
print('QQQ -10% episodes', len(eps))
for p, d10, t, depth in eps: print(f'  peak {p.date()}  -10% {d10.date()}  trough {t.date()}  {depth:.0%}')
rows = []
yrs = (cal[-1] - pd.Timestamp('2011-06-01')).days / 365.25
for name, f in F.items():
    f = f[f.index >= '2011-06-01']
    leads, dds, caught = [], [], 0
    for p, d10, t, depth in eps:
        w = f[(f.index >= p - pd.Timedelta(days=30)) & (f.index <= d10)]
        on = w[w]
        if len(on):
            first = on.index[0]; caught += 1
            leads.append(int(((cal > first) & (cal <= d10)).sum())); dds.append(qc[first] / qc[p] - 1)
    onset = f & ~f.shift(1, fill_value=False)
    starts = onset[onset].index
    false = 0
    for s in starts:
        k = cal.get_loc(s); fut = qc.iloc[k:k + 61]
        if (fut / qc.iloc[:k + 1].iloc[-252:].max() - 1).min() > -0.10: false += 1
    # cost: QQQ return on days the flag is on (next day), annualised share
    r = qc.pct_change().shift(-1)[f.index]
    rows.append({'flag': name, 'caught': f'{caught}/{len(eps)}', 'lead_med_days': np.median(leads) if leads else None,
                 'dd_at_first_med': np.median(dds) if dds else None, 'false_per_year': round(false / yrs, 1),
                 'time_on': round(f.mean(), 2), 'qqq_ret_when_on_ann': round(r[f].mean() * 252, 3), 'qqq_ret_when_off_ann': round(r[~f].mean() * 252, 3)})
print(pd.DataFrame(rows).set_index('flag').to_string())
