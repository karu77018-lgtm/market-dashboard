import yfinance as yf,json,pandas as pd,time,os
R='../../'
t=sorted(json.load(open(R+'chart-data/index.json'))['ticker_to_shard'])
os.makedirs('o',exist_ok=True)
for i in range(0,len(t),200):
    f=f'o/{i}.pkl'
    if os.path.exists(f): continue
    m={x.replace('.','-'):x for x in t[i:i+200]}
    d=yf.download(list(m),start='2013-01-01',end='2026-12-25',auto_adjust=True,progress=False,threads=8)[['Open','High','Low','Close','Volume']].astype('float32')
    d.rename(columns=m,level=1).to_pickle(f);time.sleep(.5)
