"""Daily bars (split-adjusted, not dividend-adjusted, like the earlier v8 chart fetch) for the chart tickers."""
import json, os, sys, time, pandas as pd, yfinance as yf
idx=json.load(open('/home/user/market-dashboard/chart-data/index.json'))
tick=sorted(idx['ticker_to_shard'])+['SPY','QQQ','IWM']
todo=[t for t in tick if not os.path.exists(f'bars/{t}.csv')]
print('todo',len(todo),flush=True)
for b in range(0,len(todo),80):
    ch=todo[b:b+80]; ys=[t.replace('.','-') for t in ch]
    for a in range(4):
        try:
            d=yf.download(ys,start='2013-01-01',progress=False,auto_adjust=False,threads=True,group_by='ticker'); break
        except Exception as e: print('err',e,flush=True); time.sleep(20)
    for t,y in zip(ch,ys):
        try: f=d[y][['Open','High','Low','Close','Volume']].dropna()
        except KeyError: continue
        if len(f)==0: continue
        f.columns=['open','high','low','close','volume']; f.index.name='date'; f.to_csv(f'bars/{t}.csv')
    print(b+len(ch),len(os.listdir('bars')),flush=True)
