import pandas as pd, glob, os
LAST='2026-12-01'
fr={k:{} for k in ('open','high','low','close','volume')}
for f in glob.glob('bars/*.csv'):
    t=os.path.basename(f)[:-4]; d=pd.read_csv(f,index_col=0,parse_dates=True); d=d[~d.index.duplicated(keep='last')]
    d=d[(d.close>0)&(d.high>=d.low)]
    if len(d)<60: continue
    for k in fr: fr[k][t]=d[k]
P={k:pd.DataFrame(v).sort_index() for k,v in fr.items()}
cal=P['close']['SPY'].dropna().loc[:LAST].index
for k in P: P[k]=P[k].reindex(cal).astype('float32'); P[k].to_pickle(f'{k}.pkl')
print(P['close'].shape, cal[0].date(), cal[-1].date())
