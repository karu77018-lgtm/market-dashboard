import yfinance as yf,json,glob,time,os,pandas as pd,sys
T=sorted({t for f in glob.glob('/home/claude/karu77018-lgtm/market-dashboard/chart-data/shard-*.json') for t in json.load(open(f))}|{'QQQ','SPY','TQQQ'})
os.makedirs('raw',exist_ok=True);t0=time.time()
B=[T[i:i+100] for i in range(0,len(T),100)]
for r in range(4):
    for n,b in enumerate(B):
        p=f'raw/{n}.pkl';have=pd.read_pickle(p) if os.path.exists(p) else {}
        miss=[t for t in b if t not in have]
        if not miss or (r and len(miss)==0):continue
        try:d=yf.download(miss,start='2013-01-01',end='2026-12-25',auto_adjust=True,progress=False,threads=8,timeout=25,group_by='ticker')
        except Exception as e:print('ERR',n,repr(e)[:100],flush=True);time.sleep(20);continue
        k=0
        for t in miss:
            if t in d.columns.get_level_values(0):
                x=d[t].dropna(subset=['Close'])
                if len(x):have[t]=x[['Open','High','Low','Close','Volume']].astype('float64');k+=1
        pd.to_pickle(have,p);print(r,n,len(b),'got',k,round(time.time()-t0),flush=True)
        if k<len(miss)*.5 and r==0:time.sleep(15)
print('DONE',flush=True)
