import pandas as pd,yfinance as yf,time,os
c=pd.read_pickle('c.pkl');L=sorted(x for x in c.columns if c[x].notna().sum()>60)
L=['SPY','QQQ']+L;t0=time.time()
for i in range(0,len(L),80):
    f=f'l/{i}.pkl'
    if os.path.exists(f): continue
    if time.time()-t0>560: break
    for k in range(3):
        try:
            q=yf.download(L[i:i+80],start='2013-01-01',progress=False,auto_adjust=True,threads=6)
            if q['Close'].notna().any().sum()>.9*len(L[i:i+80]): q.astype('float32').to_pickle(f);break
        except Exception as e: pass
        time.sleep(20)
import glob;print(len(glob.glob('l/*.pkl')),(len(L)+79)//80,int(time.time()-t0))
