import pandas as pd, yfinance as yf, requests
def save(sym, name, start):
    d = yf.download(sym, start=start, progress=False, auto_adjust=True)
    d.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in d.columns]
    d.rename_axis('date').reset_index().to_csv(name, index=False); print(name, len(d), d.index[-1].date())
save('QQQ', 'x_QQQ_full.csv', '1999-03-01'); save('TQQQ', 'x_TQQQ.csv', '2010-01-01'); save('^VIX', 'x_VIX.csv', '1990-01-01'); save('GC=F', 'x_GOLD.csv', '2000-01-01')
for sid, fn in (('BAMLH0A0HYM2', 'hy.csv'), ('BAA10Y', 'baa.csv')):
    r = requests.get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}', timeout=60); open(fn, 'w').write(r.text); print(fn, r.text.count('\n'))
