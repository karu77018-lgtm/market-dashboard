"""Liquid list as in the allocation study: price >= $10 and 50-day dollar volume >= $20M on 2026-11-26 (1,717 names
here; the study had 1,716), from the split-adjusted chart-ticker panel built by fetch_raw.py + panel.py."""
import os, pandas as pd
C=pd.read_pickle('close.pkl').astype(float); V=pd.read_pickle('volume.pkl').astype(float)
d='2026-11-26'; dv=(C*V).loc[:d].iloc[-50:].mean(); px=C.loc[:d].iloc[-1]
keep=sorted(set(C.columns[(dv>=20e6)&(px>=10)])|{'SPY','QQQ','IWM'})
os.makedirs('adj/bars',exist_ok=True); pd.Series(keep).to_csv('adj/universe.csv',index=False,header=False); print(len(keep))
