"""本命 without high days-to-cover names (2020-02 .. 2026-08), on the research engine (fullrule_sim)."""
import numpy as np, pandas as pd, importlib, sys
C = pd.read_pickle('w_close.pkl'); L = pd.read_pickle('w_low.pkl'); V = pd.read_pickle('w_volume.pkl')
sig = pd.read_pickle('honmei.pkl')
# current extra conditions on the site: UD ratio < 1.4 (from 2026-11-24) and close >= 2x the 52-week low (from 2026-11-27)
chg = C.pct_change(fill_method=None)
upv = V.where(chg > 0).rolling(50, min_periods=15).mean(); dnv = V.where(chg < 0).rolling(50, min_periods=15).mean()
ud = upv / dnv
low252 = L.rolling(252, min_periods=200).min()
def at(df, d, t):
    try: return df.at[d, t]
    except KeyError: return np.nan
sig['ud'] = [at(ud, d, t) for d, t in zip(sig.date, sig.ticker)]
sig['x_low'] = [at(C, d, t) / at(low252, d, t) for d, t in zip(sig.date, sig.ticker)]
cur = sig[(sig.ud < 1.4) & (sig.x_low >= 2.0)].copy()
print('signals', len(sig), 'current-rule', len(cur))
# days to cover, known 11 days after settlement; top fifth among trend-template names at that settlement date
si = pd.read_parquet('/home/claude/narr-work/short_interest.parquet')
si['settlementDate'] = pd.to_datetime(si['settlementDate']); si = si.drop_duplicates(['symbolCode', 'settlementDate'])
ma50, ma150, ma200 = (C.rolling(n).mean() for n in (50, 150, 200)); hi = C.rolling(252, min_periods=200).max()
dvr = (C * V).rolling(50, min_periods=40).mean().rank(axis=1, pct=True)
tt = (C > ma50) & (ma50 > ma150) & (ma150 > ma200) & (ma200 > ma200.shift(20)) & (C >= 0.75 * hi)
rows = []
for sd, g in si.groupby('settlementDate'):
    i = C.index.searchsorted(sd)
    if i >= len(C.index): continue
    d0 = C.index[min(i, len(C.index) - 1)]
    # 本命 come from the most traded names, whose days to cover are low: compare with liquid (top 20% dollar volume) trend-template names
    okc = (tt.loc[d0].fillna(False) & (dvr.loc[d0] >= 0.8)).to_numpy()
    pool = g[g.symbolCode.isin(tt.columns[okc])]
    if len(pool) < 30: continue
    th = pool.daysToCoverQuantity.quantile(0.8)
    for r in g.itertuples():
        rows.append((sd + pd.Timedelta(days=11), r.symbolCode, r.daysToCoverQuantity, bool(r.daysToCoverQuantity >= th)))
k = pd.DataFrame(rows, columns=['known', 'ticker', 'dtc', 'high']).sort_values('known')
k['known'] = k['known'].astype('datetime64[ns]')
cur['date'] = cur['date'].astype('datetime64[ns]')
cur = cur.sort_values('date')
cur = pd.merge_asof(cur, k, left_on='date', right_on='known', by='ticker', direction='backward', tolerance=pd.Timedelta(days=40))
cur = cur[cur.date >= '2020-02-01'].copy()
cur['high'] = cur['high'].astype('boolean').fillna(False).astype(bool)
print('2020+ signals', len(cur), 'with SI', int(cur.dtc.notna().sum()), 'high DTC', int(cur.high.sum()), 'median DTC', cur.dtc.median())
sim = importlib.import_module('fullrule_sim')
def run(df, name):
    sim.sig = df[['date', 'ticker', 'rs189']].copy()
    # rebuild the module's per-day lists and breakout health from the given signals
    sim.by_day = {d: g.sort_values('rs189', ascending=False).ticker.tolist() for d, g in sim.sig.groupby('date')}
    out = []
    for qm in ('none', 'switch'):
        r = sim.run(start='2020-02-03', end='2026-08-31', qmode=qm); out.append(r)
    e = sim.run.last
    h1 = e.loc[:'2022-12-31']; h2 = e.loc['2023-01-01':]
    cg = lambda s: (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
    print(f"{name:24s} 株だけ {out[0][0]:.1%} DD {out[0][1]:.1%} | 余剰QQQ切替 {out[1][0]:.1%} DD {out[1][1]:.1%} | 20-22 {cg(h1):.1%} 23-26 {cg(h2):.1%} | 年{out[0][3]:.0f}件", flush=True)
    return out[0][0], out[1][0], cg(h1), cg(h2)
base = run(cur, '今のルール')
keep = cur[~cur.high]
f = run(keep, '買い戻し日数 上位20%を除外')
share = 1 - len(keep) / len(cur)
rs = np.random.RandomState(7); R = []
for s in range(20):
    m = rs.rand(len(cur)) >= share
    sim.sig = cur[m][['date', 'ticker', 'rs189']]
    sim.by_day = {d: g.sort_values('rs189', ascending=False).ticker.tolist() for d, g in sim.sig.groupby('date')}
    a = sim.run(start='2020-02-03', end='2026-08-31', qmode='none')[0]; R.append(a)
R = np.array(R)
print(f'ランダムに{share:.0%}除外 x20 (株だけ): {R.min():.1%}〜{R.max():.1%} 中央 {np.median(R):.1%}；除外版が上回った割合 {(f[0] > R).mean():.0%}')
# per-signal: forward 20 / 60 sessions from the signal close, high vs rest
fw = []
for r in cur.itertuples():
    i = C.index.get_loc(r.date); j = C.columns.get_loc(r.ticker)
    for h in (20, 60):
        if i + h < len(C.index):
            fw.append((bool(r.high), h, C.iat[i + h, j] / C.iat[i, j] - 1))
fw = pd.DataFrame(fw, columns=['high', 'h', 'ret']).dropna()
print(fw.groupby(['h', 'high'])['ret'].agg(['count', 'median', 'mean', lambda s: (s > 0).mean()]).round(3))
