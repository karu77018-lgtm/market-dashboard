from eng2 import *
B=base();V=[('今',{})]
for sz in (1/6,.2,.225,.25):
    for sp in (.04,.05,.06,.07,.08):
        V.append((f'初回{sz*100:.1f}% 損切り{sp*100:.0f}%',dict(size=sz,stop=sp)))
V+=[('20%/5% 買い増し+7,15',dict(size=.2,stop=.05,adds=(.07,.15))),('20%/5% 1銘柄50%',dict(size=.2,stop=.05,name_cap=.5)),('20%/5% 上限100%',dict(size=.2,stop=.05,stock_cap=1.)),('20%/5% 5枠',dict(size=.2,stop=.05,slots=5)),('20% ADR×1',dict(size=.2,stopadr=1.)),('20% ADR×1.25',dict(size=.2,stopadr=1.25))]
# 約定日のギャップ（寄りで分かる）：前日終値比
gap=np.vstack([O[1:]/C[:-1]-1,np.full((1,K),np.nan)]);s=sig()
for x in(.01,.02,.03):V.append((f'寄りが+{x:.0%}超なら見送り',dict(by=ord_by(s&~(gap>x)))))
for x in(-.03,-.02,-.01):V.append((f'寄りが{x:.0%}未満なら見送り',dict(by=ord_by(s&~(gap<x)))))
q=pd.Series(QC);hh=q.rolling(252).max().to_numpy()
for x in(.005,.01,.015,.02):V.append((f'QQQが高値{x:.1%}以内は新規なし',dict(reg=REG&~(QC>=hh*(1-x)))))
V.append(('20%/5%＋高値1%以内なし',dict(size=.2,stop=.05,reg=REG&~(QC>=hh*.99))))
br=np.nanmean(np.where(Z['liq'],C>Z['m50'],np.nan),1)*100
for x in(30,40,50):V.append((f'50日線の上が{x}%未満は新規なし',dict(reg=REG&(br>=x))))
D=show([row(n,B,**k) for n,k in V]);D.to_pickle('imp2.pkl')
print('コスト0.3%');
for n,k in (('今',{}),('16.7/5',dict(stop=.05)),('20/8',dict(size=.2)),('20/5',dict(size=.2,stop=.05)),('20/6',dict(size=.2,stop=.06))):print(n,np.round(three(go2(cost=.003,**k)),1),np.round(three(go2(cost=.003,**k,**SL)),1))
yr_=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(1)
print(pd.DataFrame({'今':yr_(go2()),'20/8':yr_(go2(size=.2)),'16.7/5':yr_(go2(stop=.05)),'20/5':yr_(go2(size=.2,stop=.05)),'20/6':yr_(go2(size=.2,stop=.06)),'今・全体':yr_(go2(**SL)),'20/5全体':yr_(go2(size=.2,stop=.05,**SL))}).T.to_string())
# 前半で選んで後半で試す
keys=[(sz,sp) for sz in(1/6,.2,.225,.25) for sp in(.04,.05,.06,.07,.08)];R={k:three(go2(size=k[0],stop=k[1])) for k in keys}
for a,b,n in((2,4,'前半で選ぶ'),(4,2,'後半で選ぶ')):
    k=max(keys,key=lambda k:R[k][a]/-R[k][a+1]);print(n,k,'もう片方',np.round(R[k][b],1),np.round(R[k][b+1],1),'今',np.round(R[(1/6,.08)][b],1),np.round(R[(1/6,.08)][b+1],1))
