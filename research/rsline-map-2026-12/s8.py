from study import *
bal=pd.read_pickle('bal.pkl');idx=C.index;ds=pd.DatetimeIndex(dates);ds=ds[ds<=idx[-61]]
D=pd.concat([q.shift(-i) for i in range(1,61)],axis=1).min(axis=1)/q-1
y=D.reindex(ds);print(y.describe().round(3).to_dict(), q.isna().sum())
X=pd.DataFrame({'x':bal,'dist':-qoff,'ma':q/q.rolling(200).mean(),'lowvol':-q.pct_change().rolling(20).std(),'br':((C>C.rolling(50).mean())&liq).sum(axis=1)/liq.sum(axis=1)}).reindex(ds)
print(X.describe().round(3).to_string())
k=X.notna().all(axis=1);Z=((X-X[k].mean())/X[k].std())[k].to_numpy(float);Y=y[k].to_numpy(float)
fit=lambda Z,Y:np.linalg.lstsq(np.c_[np.ones(len(Z)),Z],Y,rcond=None)[0][1:]*100
print('係数 %/σ',fit(Z,Y).round(2),'相関',np.corrcoef(Z[:,0],Y)[0,1].round(2))
rng=np.random.default_rng(2);L=26;B=[];T=[]
hi,lo=np.quantile(Z[:,0],[2/3,1/3])
for _ in range(3000):
    i=np.concatenate([np.arange(s,s+L) for s in rng.integers(0,len(Y)-L+1,len(Y)//L+1)])[:len(Y)]
    B.append(fit(Z[i],Y[i])[0]);a=Y[i][Z[i,0]>hi];b=Y[i][Z[i,0]<=lo];T.append(((a<-.08).mean()-(b<-.08).mean(),a.mean()-b.mean()))
T=np.array(T);print('x係数90%',np.quantile(B,[.05,.95]).round(2),'急落率差90%',np.quantile(T[:,0],[.05,.95]).round(2),'DD差90%',np.quantile(T[:,1],[.05,.95]).round(3))
a=Y[Z[:,0]>hi];b=Y[Z[:,0]<=lo];print('急落率',(a<-.08).mean(),(b<-.08).mean(),(Y<-.08).mean(),len(a),len(b))
# 独立な急落の始まりで見る: 200日線の上だけ
on=q200.reindex(ds)[k].values
for n,m in (('200上',on),('200下',~on)):
    a=Y[m&(Z[:,0]>hi)];b=Y[m&(Z[:,0]<=lo)];print(n,len(a),(a<-.08).mean().round(2),len(b),(b<-.08).mean().round(2))
v=bal.dropna();print('今',v.iloc[-1],'分位',(bal.reindex(dates)<=v.iloc[-1]).mean().round(2),'境界',bal.reindex(dates).quantile([1/3,2/3]).round(4).tolist())
# 前日比較で当てはまりやすい外れ: 攻め優勢でも急落した日
e=ds[k.values][(Z[:,0]>hi)&(Y<-.08)];print('攻め優勢で急落',sorted({str(x)[:7] for x in e}))
