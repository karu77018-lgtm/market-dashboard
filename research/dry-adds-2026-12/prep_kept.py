"""production as of 2026-11-24: 本命 with UD50 >= 1.4 skipped (sig_ud.pkl), sleeve rises at most 25%/session (fund25.pkl)"""
import numpy as np, pandas as pd, x2
C,V=(pd.read_pickle(f'{k}.pkl').astype('float64') for k in ('close','volume'))
sig=pd.read_pickle('honmei.pkl'); tick=sorted(set(sig.ticker))
ud=x2.updn(C[tick],V[tick],50); u=np.array([ud.at[d,t] for d,t in zip(sig.date,sig.ticker)])
m=~(u>=1.4); sig[m].reset_index(drop=True).to_pickle('sig_ud.pkl'); print('UD filter keeps',round(m.mean()*100,1),'%',m.sum())
P=pd.read_pickle('tqfund.pkl')['proxy']; idx=P.index
rd=lambda f: pd.read_csv(f,parse_dates=['date']).set_index('date')
t=rd('x_TQQQ.csv').reindex(idx); to,tc=t.open.to_numpy(),t.close.to_numpy()
full=P.full.fillna(False).to_numpy(bool); w0=P.w.fillna(0).to_numpy(); w=w0.copy()
for i in range(1,len(w)):
    if w[i]>w[i-1]+1e-9 and not full[i]: w[i]=min(w0[i],w[i-1]+0.25)
nav_o=np.ones(len(idx)); nav_c=np.ones(len(idx)); ut=0.0; cash=1.0
for i in range(1,len(idx)):
    no=ut*to[i]+cash; wt=w[i-1]; ut=wt*no/to[i]; cash=no*(1-wt); nav_o[i]=no; nav_c[i]=ut*tc[i]+cash
df=P.copy(); df['w']=w; df['nav_o']=nav_o; df['nav_c']=nav_c; pd.to_pickle({'proxy':df},'fund25.pkl'); print('fund25 ok')
