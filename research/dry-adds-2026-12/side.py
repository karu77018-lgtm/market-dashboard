"""side series like yfinance auto_adjust=True, via the Yahoo chart API (same session type as fetch.py)"""
import time, pandas as pd
from curl_cffi import requests as cr
s=cr.Session(impersonate="chrome"); P2=int(time.time())
for sym,fn,start in (('QQQ','x_QQQ_full.csv','1999-03-01'),('TQQQ','x_TQQQ.csv','2010-01-01'),('^VIX','x_VIX.csv','1990-01-01'),('GC=F','x_GOLD.csv','2000-01-01')):
    P1=int(time.mktime(time.strptime(start,'%Y-%m-%d')))
    r=s.get(f'https://query2.finance.yahoo.com/v8/finance/chart/{sym}',params={'period1':P1,'period2':P2,'interval':'1d','events':'split,div'},timeout=30)
    res=r.json()['chart']['result'][0]; q=res['indicators']['quote'][0]
    adj=res['indicators'].get('adjclose',[{}])[0].get('adjclose') or q['close']
    d=pd.DataFrame({k:q[k] for k in ('open','high','low','close','volume')},index=pd.to_datetime(res['timestamp'],unit='s')-pd.Timedelta(hours=4))
    d.index=d.index.normalize(); d['adj']=adj; d=d.dropna(subset=['close']); f=d.adj/d.close
    for k in ('open','high','low'): d[k]=d[k]*f
    d['close']=d.adj; d=d.drop(columns='adj'); d=d[~d.index.duplicated(keep='last')]
    d.rename_axis('date').reset_index().to_csv(fn,index=False); print(sym,len(d),d.index[0].date(),d.index[-1].date()); time.sleep(2)
