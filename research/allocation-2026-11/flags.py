"""Risk-off flags (known at each close), shared by detect.py and overlay.py."""
import numpy as np, pandas as pd
rd = lambda f: pd.read_csv(f, parse_dates=[0]).set_index(pd.read_csv(f, nrows=0).columns[0])
q = rd('x_QQQ_full.csv'); cal = q.index
qc, qv = q['close'], q['volume']
def fred(fn, lag_days):
    s = pd.read_csv(fn, parse_dates=['observation_date']).set_index('observation_date').iloc[:, 0]
    s = pd.to_numeric(s, errors='coerce').dropna()
    s.index = s.index + pd.Timedelta(days=lag_days)          # publication lag
    return s.reindex(s.index.union(cal)).ffill().reindex(cal)
hy = fred('hy.csv', 1); baa = fred('baa.csv', 1)
hyp = pd.concat([baa[:hy.first_valid_index() - pd.Timedelta(days=1)] * (hy.dropna().iloc[0] / baa.asof(hy.first_valid_index())), hy[hy.first_valid_index():]])
nfci = fred('nfci.csv', 5)
walcl, tga, rrp = fred('walcl.csv', 3), fred('wtregen.csv', 3), fred('rrp.csv', 1).fillna(0)
netliq = walcl / 1e3 - tga / 1e3 - rrp / 1e3
sphb, splv = rd('x_SPHB.csv')['close'].reindex(cal), rd('x_SPLV.csv')['close'].reindex(cal)
vix, vix3 = rd('x_VIX.csv')['close'].reindex(cal), rd('x_VIX3M.csv')['close'].reindex(cal)
s200, s50 = qc.rolling(200).mean(), qc.rolling(50).mean()
dd52 = qc / qc.rolling(252).max() - 1
dist = ((qc.pct_change() <= -0.002) & (qv > qv.shift(1))).rolling(25).sum()
C = pd.read_pickle('close.pkl').astype('float64').drop(columns=['SPY', 'QQQ'])
above50 = (C > C.rolling(50).mean()).sum(axis=1) / C.notna().sum(axis=1)
above50 = above50.reindex(cal)
F = {
    'S1 QQQ 200日線割れ': qc < s200,
    'S2 緊急（52週高値-15%・10日-10%）': (dd52 <= -0.15) | (qc / qc.shift(10) - 1 <= -0.10),
    'S3 HYスプレッド拡大': hyp > hyp.rolling(40).mean() * 1.075,
    'S4 SPHB/SPLV 20日-5%': (sphb / splv) / (sphb / splv).shift(20) - 1 <= -0.05,
    'S5 NFCI 4週+0.05': nfci - nfci.shift(20) >= 0.05,
    'S6 VIX期間構造の逆転': vix / vix3 >= 1.0,
    'S7 QQQ 50日線割れ': qc < s50,
    'S9 50日線上の割合40%未満': above50 < 0.40,
    'S10 ネット流動性13週減': netliq - netliq.shift(65) < 0,
    'S11 売り抜け日6日以上': dist >= 6,
}
F = {k: v.reindex(cal).fillna(False).astype(bool) for k, v in F.items()}
