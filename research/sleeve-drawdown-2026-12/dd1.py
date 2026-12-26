from eng3 import *
e=go3();s=go3(sleeve=False);f=pd.Series(FC,idx)['2015':];q=pd.Series(QC,idx)['2015':]
def eps(x,n=8):
    x=x.copy();r=[];pk=x.cummax();dd=x/pk-1;y=dd.copy()
    while len(r)<n and y.min()<-.1:
        t=y.idxmin();p=x[:t].idxmax();a=x[t:];rec=a[a>=x[p]];z=rec.index[0] if len(rec) else x.index[-1];r.append((p,t,z,dd[t]));y[p:z]=0
    return r
W=pd.Series(pd.read_pickle('sub/tqfund.pkl')['proxy'].w).reindex(idx).ffill();sh=pd.Series(SHARE,idx);fu=pd.Series(FULL,idx)
print('peak trough recovery DD | stocks sleeve単体 QQQ | 枠の平均比率 TQQQ平均 大底フル日')
for p,t,z,d in eps(e):print(p.date(),t.date(),z.date(),round(d*100,1),'|',*(round((x[t]/x[p]-1)*100,1) for x in(s,f,q)),'|',round(sh[p:t].mean(),2),round((W*sh)[p:t].mean(),2),int(fu[p:t].sum()),len(sh[p:t]))
