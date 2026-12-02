import os, time, pandas as pd, yfinance as yf
tick=pd.read_csv('universe.csv',header=None)[0].tolist()   # written by ../universe.py; run in adj/
todo=[t for t in tick if not os.path.exists(f'bars/{t}.csv')]
for b in range(0,len(todo),150):
    ch=todo[b:b+150]; ys=[t.replace('.','-') for t in ch]
    for a in range(4):
        try: d=yf.download(ys,start='2013-01-01',progress=False,auto_adjust=True,threads=True,group_by='ticker'); break
        except Exception as e: print('err',e,flush=True); time.sleep(20)
    for t,y in zip(ch,ys):
        try: f=d[y][['Open','High','Low','Close','Volume']].dropna()
        except KeyError: continue
        if len(f)==0: continue
        f.columns=['open','high','low','close','volume']; f.index.name='date'; f.to_csv(f'bars/{t}.csv')
    print(b+len(ch),len(os.listdir('bars')),flush=True)
