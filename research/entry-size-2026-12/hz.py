from eng2 import *
q=pd.Series(QC);hh=q.rolling(252).max().to_numpy();near=1-QC/hh
B=base();V=[('今',{})]
def z(cut,lo,hi):return lambda i,j:(lo if near[i]<=cut else hi)
for cut in(.01,.015,.02,.025,.03):
    for lo,hi in((1/12,1/6),(1/12,.2),(.1,.2),(1/12,.25),(.1,.25)):V.append((f'高値{cut*100:.1f}%内{lo*100:.0f}%/他{hi*100:.0f}%',dict(sizef=z(cut,lo,hi))))
for cut in(.01,.015,.02,.025):V.append((f'高値{cut*100:.1f}%内なし/他20%',dict(size=.2,reg=REG&~(near<=cut))))
D=show([row(n,B,**k) for n,k in V])
best=[('今',{}),('2%内8/20',dict(sizef=z(.02,1/12,.2))),('2%内なし/20',dict(size=.2,reg=REG&~(near<=.02)))]
yr_=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(1)
print(pd.DataFrame({n+a:yr_(go2(**k,**m)) for n,k in best for a,m in((' 株',{}),(' 全体',SL))}).T.to_string())
h=lambda x:(x['2026-07':].iloc[-1]/x[:'2026-06-30'].iloc[-1]-1)*100
for n,k in best:print(n,'7月以降',round(h(go2(**k)),1),round(h(go2(**k,**SL)),1),'コスト.3',np.round(three(go2(cost=.003,**k)),1))
top=['MRNA','SMCI','SNDK','PLTR','OKLO','NVDA','WDC','TSLA','APP','VST','SHOP','ZM','HOOD']
for n,k in best[1:]:
    d=[]
    for x in top:
        m=np.ones(K,bool);m[T.index(x)]=False;a,b=three(go2(mask=m,**k)),three(go2(mask=m));d.append((a[0]-b[0],a[2]-b[2],a[4]-b[4]))
    print(n,'1銘柄抜き最悪',np.min(d,0).round(1))
# 高値圏の目印を時間方向にずらした対照
m=near<=.02;i0=idx.searchsorted(pd.Timestamp('2015-01-02'));act=[three(go2(sizef=z(.02,1/12,.2)))[0],three(go2(size=.2,reg=REG&~m))[0]];r=np.random.default_rng(1);S=[]
for k in range(200):
    w=m.copy();w[i0:]=np.roll(m[i0:],int(r.integers(60,N-i0-60)));S.append((three(go2(sizef=lambda i,j:(1/12 if w[i] else .2)))[0],three(go2(size=.2,reg=REG&~w))[0]))
S=np.array(S);print('ずらした対照',np.percentile(S,[5,50,95],axis=0).round(1),'実際',np.round(act,1),'順位',[(S[:,k]<act[k]).mean()*100 for k in(0,1)])
print('高値2%内の日の割合',m[i0:][REG[i0:]].mean().round(2),'2026',m[(yr==2026)&REG].mean().round(2))
