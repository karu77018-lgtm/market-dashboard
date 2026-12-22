import pandas as pd,numpy as np
d=pd.read_pickle('../idx.pkl');f=(pd.read_pickle('../p_AdjClose.pkl')/pd.read_pickle('../p_Close.pkl')).astype('float32')
cal=d['Close']['SPY'].dropna().index;cal=cal[cal>='2013-01-02']
for k,n in(('Open','open'),('High','high'),('Low','low'),('Close','close'),('Volume','volume')):
    x=pd.read_pickle(f'../p_{k}.pkl')
    if n!='volume': x=x*f
    for s in('QQQ','SPY'):
        g=d['Adj Close'][s]/d['Close'][s] if n!='volume' else 1
        x[s]=(d[k][s]*g).reindex(x.index)
    x.reindex(cal).astype('float32').to_pickle(f'{n}.pkl')
