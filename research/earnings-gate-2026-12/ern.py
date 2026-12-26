import yfinance as yf,pandas as pd,json,glob,pickle,time,os
from concurrent.futures import ThreadPoolExecutor
E=pd.read_pickle('nc.pkl');sf=(1<<3)|(1<<4);A=set(E[(E.cd&~sf)==0].t)
Q=set()
for i in range(16):
    for x in json.load(open(f'/home/claude/replay2/site/q{i}.json')):Q.add(x['s'])
W=sorted(A|Q);print(len(A),len(Q),len(W));P='ern.pkl';D=pickle.load(open(P,'rb')) if os.path.exists(P) else {}
def f(t):
    for k in range(3):
        try:
            d=yf.Ticker(t).get_earnings_dates(limit=100);return t,None if d is None else [str(x) for x in d.index]
        except Exception as e:
            err=repr(e)[:120];time.sleep(2+3*k)
    return t,err
with ThreadPoolExecutor(4) as ex:
    for t,r in ex.map(f,[t for t in W if t not in D or not isinstance(D[t],list)]):D[t]=r
pickle.dump(D,open(P,'wb'));bad=[t for t in W if not isinstance(D[t],list) or len(D[t])<4];print('取れない',len(bad),bad[:40],[D[t] for t in bad[:3]])
