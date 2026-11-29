import numpy as np, pandas as pd, yfinance as yf, requests, io
E = '/home/claude/narr-work/engine/'
ix = yf.download(['QQQ', 'SPY'], start='2013-01-01', end='2026-11-28', progress=False, auto_adjust=True)
for k, n in (('Open', 'open'), ('High', 'high'), ('Low', 'low'), ('Close', 'close'), ('Volume', 'volume')):
    w = pd.read_pickle(E + f'w_{n}.pkl')
    w = w.join(ix[k][['QQQ', 'SPY']], how='outer')
    cal = w['SPY'].dropna().index
    w.reindex(cal).astype('float32').to_pickle(f'{n}.pkl')
def save(sym, name, start):
    d = yf.download(sym, start=start, end='2026-11-28', progress=False, auto_adjust=True)
    d.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in d.columns]
    d.rename_axis('date').reset_index().to_csv(name, index=False)
save('QQQ', 'x_QQQ_full.csv', '1999-03-01'); save('TQQQ', 'x_TQQQ.csv', '2010-01-01'); save('^VIX', 'x_VIX.csv', '1990-01-01'); save('GC=F', 'x_GOLD.csv', '2000-01-01')
for sid, fn in (('BAMLH0A0HYM2', 'hy.csv'), ('BAA10Y', 'baa.csv'), ('NFCI', 'nfci.csv'), ('WALCL', 'walcl.csv'), ('WTREGEN', 'wtregen.csv'), ('RRPONTSYD', 'rrp.csv')):
    r = requests.get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}', timeout=60); open(fn, 'w').write(r.text)
for s, fn in (('SPHB', 'x_SPHB.csv'), ('SPLV', 'x_SPLV.csv'), ('^VIX3M', 'x_VIX3M.csv'), ('HYG', 'x_HYG.csv'), ('IEF', 'x_IEF.csv')):
    save(s, fn, '2010-01-01')
print('ok', pd.read_pickle('close.pkl').shape)
