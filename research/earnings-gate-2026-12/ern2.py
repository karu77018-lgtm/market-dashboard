import numpy as np,pandas as pd,pickle
from lib import *
D=pickle.load(open('ern.pkl','rb'));E=pd.read_pickle('nc.pkl');sf=24
idn=pd.DatetimeIndex(idx).tz_localize(None).normalize()
def ev(t):
    o=set()
    for s in D.get(t) or []:
        x=pd.Timestamp(s);d=pd.Timestamp(x.date());h=x.hour+x.minute/60
        a=idn.searchsorted(d)          # 発表日（休日なら次の営業日）
        if a>=len(idn):continue
        am=(idn[a]==d and h>=12)       # 引け後
        o.add((a,a+1 if am else a,h)) # 発表日, 反応日
    return sorted(o)
TI={t:k for k,t in enumerate(T)}
if __name__=='__main__':
    # 日付の確からしさ: 反応日の値動きは普段の何倍か
    r=np.abs(C[1:]/C[:-1]-1);rows=[]
    for t in D:
        if t not in TI:continue
        j=TI[t];x=np.r_[np.nan,r[:,j]]
        for a,b,h in ev(t):
            if 60<b<len(x)-2:
                m=np.nanmedian(x[b-60:b-3]);rows.append((idn[b].year,h,x[b-1]/m,x[b]/m,x[b+1]/m))
    q=pd.DataFrame(rows,columns=['y','h','m1','z','p1']);print(q.groupby(pd.cut(q.y,[1999,2009,2014,2018,2022,2027]))[['m1','z','p1']].median(),len(q));print(q.h.round().value_counts().head(12))
    X=E[(E.cd&~sf)==0].copy();Z1=[];P1=[]
    for i,t in zip(X.i,X.t):
        e=ev(t);n=[b for a,b,h in e if b>i];p=[b for a,b,h in e if b<=i];Z1.append(n[0]-i if n else np.nan);P1.append(i-p[-1] if p else np.nan)
    X['nx']=Z1;X['pv']=P1;X.to_pickle('ern_x.pkl');print('次の決算不明',X.nx.isna().sum(),'長すぎ',(X.nx>75).sum())
    def st(z):
        r=z.R.to_numpy()
        if not len(r):return '0'
        s=np.sort(r)[::-1];k=max(1,round(len(r)*.03));g=lambda q:f"{q.mean():+.2f}" if len(q) else '-'
        return f"{len(r):4d}件 平均{r.mean():+.2f} 前{g(r[z.y<=2020])} 後{g(r[z.y>2020])} 上位3%抜き{s[k:].mean():+.2f} 勝{(r>0).mean()*100:.0f}% −1.3R以下{(r<=-1.3).mean()*100:.0f}% 最悪{r.min():.1f}"
    for n,Y in(('本命',X[X.cd==0]),('本命+黄',X)):
        print('##',n)
        for a,b in((1,2),(3,5),(6,10),(11,15),(16,30),(31,75),(1,5),(1,10),(6,75),(11,75)):print(f'次の反応まで{a}-{b}日',st(Y[(Y.nx>=a)&(Y.nx<=b)]))
        for a,b in((0,3),(4,10),(11,20),(21,40),(41,75)):print(f'  決算後{a}-{b}日',st(Y[(Y.pv>=a)&(Y.pv<=b)]))
