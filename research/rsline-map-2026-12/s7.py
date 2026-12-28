import pandas as pd,numpy as np,glob,json
from study import spy,q,R
d=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob('o/*.pkl'))],axis=1).reindex(spy.index)
o,h,l,c,v=(d[k].astype(float) for k in('Open','High','Low','Close','Volume'))
rsl=c.div(spy,axis=0);nh=rsl>=rsl.rolling(63,min_periods=63).max();pr=nh.shift(1,fill_value=False).astype(float).rolling(20,min_periods=1).max().astype(bool);first=nh&~pr
off=1-c/c.rolling(252,min_periods=200).max();dv=(c*v).rolling(50,min_periods=40).mean();liq=(c>=10)&(dv>=20e6)&c.shift(200).notna()
s50,s150,s200=(c.rolling(n).mean() for n in(50,150,200));tt=(c>s50)&(s50>s150)&(s150>s200)&(s200>s200.shift(20))&(c>=.75*h.rolling(252,min_periods=200).max())&(c>=1.3*l.rolling(252,min_periods=200).min())
rs=(c/c.shift(189)-1).where(liq).rank(axis=1,pct=True);dp=dv.where(liq).rank(axis=1,pct=True)
hit=first&liq&tt&(rs>=.8)&(off>.02)&(off<=.08)&~((dp>=.95)&(rs>=.9))
el=l.ewm(span=21,adjust=False).mean();O,L,Cc,E=o.values,l.values,c.values,el.values;idx=c.index;T=[]
for j,t in enumerate(c.columns):
    free=-1
    for i in np.flatnonzero(hit.values[:,j]):
        if i<=free or i+1>=len(idx) or not O[i+1,j]>0: continue
        e=O[i+1,j];st=e*.92;px=None;k=i+1
        while k<len(idx):
            if k>i+1 and O[k,j]<=st: px=O[k,j];break
            if L[k,j]<=st: px=st;break
            if Cc[k,j]<E[k,j]:
                if k+1<len(idx): k+=1;px=O[k,j]
                break
            k+=1
        if px is None or px!=px: px=np.nan
        free=k
        if px==px: T.append((idx[i],t,px/e-1,k-i))
T=pd.DataFrame(T,columns=['d','t','r','n']);T=T[T.d>='2014-06'];T.to_pickle('T.pkl')
bal=pd.read_pickle('bal.pkl');on=q>q.rolling(200).mean();q50=q>q.rolling(50).mean();g=(on!=on.shift()).cumsum();age=on.groupby(g).cumcount()+1
br=((c>s50)&liq).sum(axis=1)/liq.sum(axis=1);D=T.d
f=dict(全部=D.notna(),地合いOK=on[D].values)
f['停止中']=~on[D].values;f['OK・50日線上']=(on&q50)[D].values;f['OK・50日線下']=(on&~q50)[D].values
f['OK・再開60日内']=(on&(age<=60))[D].values;f['OK・銘柄50日線上>=60%']=(on&(br>=.6))[D].values;f['OK・同<60%']=(on&(br<.6))[D].values;f['OK・同<45%']=(on&(br<.45))[D].values
b=bal[D].values;qq=np.nanquantile(bal,[1/3,2/3]);f['OK・攻め優勢']=on[D].values&(b>qq[1]);f['OK・中間']=on[D].values&(b>qq[0])&(b<=qq[1]);f['OK・守り優勢']=on[D].values&(b<=qq[0])
pf=lambda r:r[r>0].sum()/-r[r<0].sum() if (r<0).any() else np.nan
for k,m in f.items():
    x=T[np.asarray(m,bool)];e=x.d<'2020-07';print(f'{k:<18} n{len(x):4d} 勝{(x.r>0).mean():.0%} 平均{x.r.mean():+.1%} PF{pf(x.r):.2f} [前{pf(x.r[e]):.2f}/後{pf(x.r[~e]):.2f}]')
x=T[on[D].values];print('OK年別',{y:(len(z),round(pf(z.r),2)) for y,z in x.groupby(x.d.dt.year)})
r=x.sort_values('d').r.values;print('8連敗以上の回数(8件窓全敗)',sum((r[i:i+8]<=0).all() for i in range(len(r)-7)),len(r))
s=json.load(open(R+'track-record/rsline-signals.json'))['signals']
for k,z in s.items():
    dd=pd.Timestamp(z['session']);print(k,z['status'],round((z['exit']/z['entry']-1)*100,1),'200上',on[dd],'50上',q50[dd],'幅',round(br[dd],2),'攻守',round(bal[dd],3),['守','中','攻'][int((bal[dd]>qq).sum())])
