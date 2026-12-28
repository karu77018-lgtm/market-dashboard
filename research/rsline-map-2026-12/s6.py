from study import *
sec=pd.Series(json.load(open(R+'seed/sector-map.json'))['sectors']).reindex(C.columns);idx=C.index
A={'攻5-守4':(['Technology','Consumer Cyclical','Communication Services','Industrials','Basic Materials'],['Utilities','Consumer Defensive','Healthcare','Real Estate']),
'攻5-守3(医療抜き)':(['Technology','Consumer Cyclical','Communication Services','Industrials','Basic Materials'],['Utilities','Consumer Defensive','Real Estate']),
'景気敏感(一般消費/資本財/素材)-守4':(['Consumer Cyclical','Industrials','Basic Materials'],['Utilities','Consumer Defensive','Healthcare','Real Estate']),
'+金融':(['Technology','Consumer Cyclical','Communication Services','Industrials','Basic Materials','Financial Services'],['Utilities','Consumer Defensive','Healthcare','Real Estate'])}
r=lambda L,M=nh5:(M.loc[:,sec.isin(L)].sum(axis=1)/liq.loc[:,sec.isin(L)].sum(axis=1))
S={k:(r(a)-r(b)).rolling(5).mean() for k,(a,b) in A.items()}
a,b=A['攻5-守4']
S['近接3%版']=(r(a,near)-r(b,near)).rolling(5).mean()
S['平滑10日']=(r(a)-r(b)).rolling(10).mean();S['平滑なし']=r(a)-r(b)
ret=C.pct_change(fill_method=None).where(liq)
S['比較:63日騰落 攻-守(中央値)']=((C/C.shift(63)-1).where(liq).loc[:,sec.isin(a)].median(axis=1)-(C/C.shift(63)-1).where(liq).loc[:,sec.isin(b)].median(axis=1))
S['比較:QQQの高値からの距離']=-(1-q/q.rolling(252).max());S['比較:QQQ/200日線']=q/q.rolling(200).mean()
S['比較:更新率全体']=nh5.sum(axis=1)/liq.sum(axis=1)
S['比較:50日線上の割合']=((C>C.rolling(50).mean())&liq).sum(axis=1)/liq.sum(axis=1)
S['比較:低ボラ(20日,逆)']=-q.pct_change().rolling(20).std()
def dd(p,n=60): return pd.concat([p.shift(-i) for i in range(1,n+1)],axis=1).min(axis=1)/p-1
ds=pd.DatetimeIndex(dates);Y={'QQQ':(q,dd(q)),'SPY':(spy,dd(spy))}
print('過去だけで決めた三分位(拡張窓,2年以上). 上位 vs 下位: 60日後平均 / 60日DD平均 / 60日内-8%超の下げ率')
for k,s in S.items():
    v=s.reindex(ds).dropna();lo=v.expanding(100).quantile(1/3).shift();hi=v.expanding(100).quantile(2/3).shift()
    o=[]
    for pn,(p,D) in Y.items():
      f=p.shift(-60)/p-1
      for per,m in (('前',v.index<'2021'),('後',v.index>='2021')):
        t=v.index[(v>hi)&m];w=v.index[(v<=lo)&m];g=lambda z,x:z.reindex(x).dropna()
        full=lambda x:[i for i in x if idx.get_loc(i)+60<len(idx)]
        t,w=full(t),full(w)
        o.append(f'{pn}{per} {g(f,t).mean()*100:+.1f}/{g(f,w).mean()*100:+.1f} DD{g(D,t).mean()*100:.1f}/{g(D,w).mean()*100:.1f} 急落{(g(D,t)<-.08).mean():.0%}/{(g(D,w)<-.08).mean():.0%} n{len(t)}/{len(w)}')
    print(f'{k}\n   ','\n    '.join(o))
# 追加情報か: 回帰 (標準化) DD ~ x + 距離 + ボラ + 200日
import numpy as np
X=pd.DataFrame({'x':S['攻5-守4'],'dist':S['比較:QQQの高値からの距離'],'ma':S['比較:QQQ/200日線'],'vol':S['比較:低ボラ(20日,逆)'],'br':S['比較:50日線上の割合'],'mom':S['比較:63日騰落 攻-守(中央値)']}).reindex(ds)
y=Y['QQQ'][1].reindex(ds);ok_=X.notna().all(axis=1)&y.notna()&(ds<=idx[-61])
def beta(X_,y_):
    Z=(X_-X_.mean())/X_.std();return np.linalg.lstsq(np.c_[np.ones(len(Z)),Z],y_,rcond=None)[0][1:]
Xo,yo=X[ok_].values,y[ok_].values
rng=np.random.default_rng(1);L=26;B=[]
for _ in range(2000):
    st=rng.integers(0,len(yo)-L,len(yo)//L+1);i=np.concatenate([np.arange(s,s+L) for s in st])[:len(yo)];B.append(np.r_[beta(pd.DataFrame(Xo[i]).values if 0 else Xo[i],yo[i]),np.corrcoef(Xo[i,0],yo[i])[0,1]])
B=np.array(B);print('\n係数(%/1σ) x,dist,ma,vol,br,mom',(beta(Xo,yo)*100).round(2),'x単独相関',round(np.corrcoef(Xo[:,0],yo)[0,1],2),'90%区間 x係数',(np.quantile(B[:,0],[.05,.95])*100).round(2),'単独相関',np.quantile(B[:,-1],[.05,.95]).round(2))
v=S['攻5-守4'].reindex(ds)
tt=pd.qcut(v,3,labels=['守','中','攻']);z=pd.DataFrame({'t':tt,'d':Y['QQQ'][1].reindex(ds),'y':ds.year},index=ds)[lambda x:x.index<=idx[-61]]
print((z.pivot_table(index='y',columns='t',values='d',aggfunc=['mean','size'],observed=False)*1).round(3).to_string())
print('直近推移',S['攻5-守4'].iloc[-60::5].round(3).to_dict())
S['攻5-守4'].to_pickle('bal.pkl')
