import pandas as pd,numpy as np,glob,json,warnings,itertools;warnings.filterwarnings('ignore')
R='../../'
q=pd.read_pickle('qqq.pkl');spy=pd.read_pickle('spy.pkl')
d=pd.concat([pd.read_pickle(f) for f in sorted(glob.glob('o/*.pkl'))],axis=1).reindex(spy.index)
o,h,l,c,v=(d[k].astype('float32') for k in('Open','High','Low','Close','Volume'));idx=c.index
dv=(c*v).rolling(50,min_periods=40).mean();liq=(c>=10)&(dv>=20e6)&c.shift(252).notna()
s50,s150,s200=(c.rolling(n).mean() for n in(50,150,200))
hi=h.rolling(252,min_periods=200).max();lo=l.rolling(252,min_periods=200).min()
rk=(c/c.shift(189)-1).where(liq).rank(axis=1,pct=True);dp=dv.where(liq).rank(axis=1,pct=True)
tt=(c>s50)&(s50>s150)&(s150>s200)&(s200>s200.shift(20))&(c>=.75*hi)&(c>=1.3*lo)
rsl=c.div(spy,axis=0);nh=rsl>=rsl.rolling(252,min_periods=252).max();nh5=nh.rolling(5).max().fillna(0).astype(bool)
w=c.resample('W-FRI').last();ma=w.rolling(30).mean();st2=(w>ma)&(ma>=ma.shift(4))
lab=pd.Series(idx,idx).groupby(idx.to_period('W-FRI')).transform('last')
# 週末終値で確定、週中は前週
st2.index=[p for p in w.index];pos=st2.reindex(idx.union(st2.index)).ffill().shift(0)
wk=pd.Series(idx.to_period('W-FRI').end_time.normalize(),idx);S=st2.reindex(wk.values);S.index=idx
P=st2.shift(1).reindex(wk.values);P.index=idx;last=(lab.values==idx.values)
st2=pd.DataFrame(np.where(last[:,None],S.fillna(False).values,P.fillna(False).values).astype(bool),idx,c.columns)
v50=v.rolling(50).mean();ch=c/c.shift(1)-1
ud=v.where(ch>0,0).rolling(50).mean()/v.where(ch<0,0).rolling(50).mean()
rng=(h-l)/c
K={'TT':tt,'RS線更新':nh5,'ステージ2':st2,'RS189>=80':rk>=.8,'52週高値5%内':c>=.95*hi,'集積(UD>=1.2)':ud>=1.2,
 '出来高急増(5日内+2%&1.5倍)':((ch>.02)&(v>=1.5*v50)).rolling(5).max().fillna(0).astype(bool),'出来高枯れ':v.rolling(5).mean()<=.9*v50,'値幅縮小':rng.rolling(10).mean()<=.9*rng.rolling(50).mean(),'安値から2倍':c>=2*lo}
K={k:(x&liq) for k,x in K.items()};on=q>q.rolling(200).mean()
el=l.ewm(span=21,adjust=False).mean()
if __name__=='__main__':
  print('重なり: 列の条件を満たす銘柄のうち行も満たす割合')
  ks=list(K);sm=slice(260,None,20)
  A={k:K[k].values[sm] for k in ks};print(pd.DataFrame({b:{a:round((A[a]&A[b]).sum()/A[b].sum(),2) for a in ks} for b in ks}).to_string())
  dates=[i for i in range(260,len(idx),5)]
  sets={'全体':liq,'TT':K['TT'],'TT+S2':K['TT']&K['ステージ2'],'TT+RS線':K['TT']&K['RS線更新'],'TT+RS線+S2':K['TT']&K['RS線更新']&K['ステージ2']}
  T3=sets['TT+RS線+S2']
  for k in ks[3:]: sets['3つ+'+k]=T3&K[k]
  sets['3つ+枯れ+縮小']=T3&K['出来高枯れ']&K['値幅縮小'];sets['3つ+集積+急増']=T3&K['集積(UD>=1.2)']&K['出来高急増(5日内+2%&1.5倍)']
  sets['3つ+RS189+枯れ+縮小']=sets['3つ+枯れ+縮小']&K['RS189>=80'];sets['3つ+RS189+2倍']=T3&K['RS189>=80']&K['安値から2倍']
  sets['TT・RS線なし+RS189+枯れ+縮小']=K['TT']&~K['RS線更新']&K['RS189>=80']&K['出来高枯れ']&K['値幅縮小']
  core=['TT','RS線更新','ステージ2','RS189>=80','52週高値5%内','集積(UD>=1.2)','出来高枯れ','値幅縮小']
  N=sum(K[k].astype(int) for k in core)
  for a,b in((0,1),(2,3),(4,4),(5,5),(6,6),(7,7),(8,8)): sets[f'{a}-{b}個一致' if a!=b else f'{a}個一致']=liq&(N>=a)&(N<=b)
  for H in(20,60):
    F=(c.shift(-H)/c-1).where(liq).values;print(f'\n{H}日後 全体との差(平均) OK時[前/後] 勝ち年 中央値差 上位10%率 | 停止中')
    m=np.nanmean(F,axis=1);md=np.nanmedian(F,axis=1);cut=np.nanquantile(np.where(np.isfinite(F),F,np.nan),.9,axis=1)
    for k,s in sets.items():
      s=s.values;r=[]
      for i in dates:
        if i+H>=len(idx): continue
        x=F[i][s[i]];x=x[np.isfinite(x)]
        if len(x)<3: continue
        r.append((idx[i].year,on.iloc[i],x.mean()-m[i],np.median(x)-md[i],(x>=cut[i]).mean(),len(x)))
      r=pd.DataFrame(r,columns=list('yomdtn'))
      if r.empty: continue
      g=r[r.o];b=r[~r.o];yy=g.groupby('y').m.mean()
      print(f'{k:<28} n{g.n.mean():4.0f} {g.m.mean()*100:+.2f} [{g.m[g.y<2020].mean()*100:+.2f}/{g.m[g.y>=2020].mean()*100:+.2f}] {(yy>0).sum()}/{len(yy)} 中{g.d.mean()*100:+.2f} 上{g.t.mean():.0%} | {b.m.mean()*100:+.2f}')
