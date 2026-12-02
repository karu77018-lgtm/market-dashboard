"""Today's 本命 extras (as forced-flows-2026-11/dtc_on_honmei.py): UD ratio < 1.4 and close >= 2x the 52-week low."""
import numpy as np, pandas as pd
C=pd.read_pickle('close.pkl').astype('float64'); L=pd.read_pickle('low.pkl').astype('float64'); V=pd.read_pickle('volume.pkl').astype('float64')
sig=pd.read_pickle('honmei_all.pkl')
chg=C.pct_change(fill_method=None)
ud=V.where(chg>0).rolling(50,min_periods=15).mean()/V.where(chg<0).rolling(50,min_periods=15).mean()
low252=L.rolling(252,min_periods=200).min()
ix=C.index.get_indexer(sig.date); jx=C.columns.get_indexer(sig.ticker)
sig['ud']=ud.to_numpy()[ix,jx]; sig['x_low']=(C/low252).to_numpy()[ix,jx]
cur=sig[(sig.ud<1.4)&(sig.x_low>=2.0)][['date','ticker','rs189']].reset_index(drop=True)
cur.to_pickle('honmei.pkl'); print('all',len(sig),'current rule',len(cur))
