import pandas as pd,numpy as np,glob,json,re
R='../../'
d=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob('p/*.pkl'))],axis=1)
d=d.loc[:,~d.columns.duplicated()].sort_index()
C=d['Close'].copy();V=d['Volume'].copy()
ok=C['SPY'].notna();C=C[ok];V=V[ok]
spy=C.pop('SPY');qqq=C.pop('QQQ');V=V.drop(columns=['SPY','QQQ'])
C.to_pickle('C.pkl');V.to_pickle('V.pkl');spy.to_pickle('spy.pkl');qqq.to_pickle('qqq.pkl')
print(C.shape)
