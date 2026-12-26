from eng2 import *
q=pd.Series(QC);near=1-QC/q.rolling(252).max().to_numpy()
SZ=dict(sizef=lambda i,j:(1/12 if near[i]<=.02 else .2))
liq=Z['liq'].astype(bool);rk=lambda a:(dfm(np.where(liq,a,np.nan).astype('float32')).rank(axis=1,pct=True).to_numpy()*100).astype('float32')
lag=lambda a,n:np.vstack([np.full((n,K),np.nan),a[:-n]]);ret=lambda n,s=0:(lag(C,s) if s else C)/lag(C,n)-1
r={n:ret(n).astype('float32') for n in(21,63,126,150,189,220,252)};vol=dfm(np.log(C/lag(C,1))).rolling(126).std().to_numpy().astype('float32')
RSx={f'RS{n}':r[n] for n in r}
RSx['IBD式(63×2+126+189+252)']=2*r[63]+r[126]+r[189]+r[252];RSx['189日・直近21日を除く']=ret(189,21);RSx['252日・直近21日を除く']=ret(252,21);RSx['126と252の平均']=(rk(r[126])+rk(r[252]))/2
RSx['63・126・189の順位平均']=(rk(r[63])+rk(r[126])+rk(r[189]))/3;RSx['189日÷ボラ']=r[189]/vol;RSx['安値からの上昇']=C/Z['lo']
import gc
base_p=parts(rs=0,dv=0);NB=None
for k,m in base_p.items():
    if k in('rs','dv'):continue
    NB=m if NB is None else NB&m
del base_p;gc.collect()
i14=np.searchsorted(idx,pd.Timestamp('2014-06-01'));NB=NB.copy();NB[:i14]=False
DVP=Z['dvp'];RSP=Z['rsp'];R0=RSP>=90;D0=DVP>=95
f=lambda s,key=None:dict(by=ord_by(s,key),**SZ)
V=[('新しい大きさ・今の選定',f(NB&R0&D0))]
for n,a in RSx.items():
    p=rk(a)
    if n!='RS189':V.append((f'{n} 上位10%',f(NB&D0&(p>=90),p)))
for n in(21,63,126,252):
    p=rk(r[n])
    for c in(50,70,80):V.append((f'＋RS{n}も上位{100-c}%',f(NB&D0&R0&(p>=c))))
for n in(63,126,252):V.append((f'RS189かRS{n}が上位10%',f(NB&D0&(R0|(rk(r[n])>=90)))))
RSx={};vol=None;gc.collect()
# 売買代金の測り方
D=Z['dv']
for n in(50,75,100,150):
    o=dfm(np.where(liq,-D,np.nan)).rank(axis=1).to_numpy();V.append((f'売買代金 上位{n}銘柄',f(NB&R0&(o<=n))))
g=(D/lag(D,63)).astype('float32');V+=[('売買代金が63日前の1.2倍以上',f(NB&R0&D0&(g>=1.2))),('同1.5倍以上',f(NB&R0&D0&(g>=1.5))),('上位10%で63日前の1.5倍以上も可',f(NB&R0&(D0|((DVP>=90)&(g>=1.5))))),('上位10%で同2倍以上も可',f(NB&R0&(D0|((DVP>=90)&(g>=2)))))]
sc=RSP+DVP
for c in(188,190,192):V.append((f'RS＋代金の合計{c}以上',f(NB&(sc>=c)&(RSP>=80)&(DVP>=85))))
# 追加の条件
for c in(.03,.035,.04,.05):V.append((f'値幅ADR {c:.1%}以上',f(NB&R0&D0&(ADR>=c))))
for c in(.06,.08):V.append((f'値幅ADR {c:.0%}未満',f(NB&R0&D0&(ADR<c))))
x50=C/Z['m50']-1
for c in(.15,.25,.35):V.append((f'50日線から+{c:.0%}以内',f(NB&R0&D0&(x50<=c))))
import json
im=json.load(open('/home/claude/karu77018-lgtm/market-dashboard/scripts/industry_map.json'));ind=pd.Series([im.get(t) for t in T]);code=ind.astype('category').cat.codes.to_numpy();P63=rk(r[63]);G=np.full(C.shape,np.nan,'float32');cols=[c for c in range(code.max()+1) if (code==c).sum()>=3]
M=np.column_stack([np.nanmean(P63[:,code==c],1) for c in cols]);M=dfm(M).rank(axis=1,pct=True).to_numpy()*100
for a,c in enumerate(cols):G[:,code==c]=M[:,[a]]
for c in(50,70,80):V.append((f'業種の強さ 上位{100-c}%',f(NB&R0&D0&(G>=c))))
for c in(80,90):V.append((f'業種が上位{100-c}%ならRS上位20%も可',f(NB&D0&(R0|((RSP>=80)&(G>=c))))))
age=np.cumsum(C==C,0)
V.append(('上場3年以内だけ',f(NB&R0&D0&(age<756)&(idx.year.to_numpy()[:,None]>=2017))))
# 買う順番
for n,k in(('売買代金の大きい順',DVP),('RS63順',P63),('値幅の大きい順',ADR),('SARが新しい順',-Z['sar']),('値幅の縮小が強い順',-Z['vc'])):V.append((f'順番 {n}',f(NB&R0&D0,k)))
B=(np.array([three(go2(mask=m,**V[0][1])) for m in SUB]),np.array([three(go2(mask=m,**V[0][1],**SL)) for m in SUB]))
D_=show([row(n,B,**k) for n,k in V]);D_.to_pickle('sel.pkl')
