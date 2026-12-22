exec(open('eng.py').read())
import pickle
V=pd.read_pickle('volume.pkl').astype('float64');det=pickle.load(open('../det.pkl','rb'))[0]
c_=[c for c in C.columns if c not in('QQQ','SPY')];CC,HH,LL,VV,OO=C[c_],HI[c_],Lw[c_],V[c_],O[c_]
r1=CC.pct_change(fill_method=None);dv=(CC*VV).rolling(50,min_periods=40).mean();liq=(CC>=10)&(dv>=20e6)
rk=lambda x:x.where(liq).rank(axis=1,pct=True)*100
ret=lambda k:CC/CC.shift(k)-1
lr=np.log1p(r1);X={}
for k in(5,21,63,126,252):X[f'rs{k}']=rk(ret(k))
s189=lr.rolling(189,min_periods=150).sum();mx=lr.rolling(189,min_periods=150).max();X['rsx']=rk(s189-mx);X['maxday']=np.expm1(mx)
X['maxday63']=np.expm1(lr.rolling(63).max());X['maxday21']=np.expm1(lr.rolling(21).max())
hi=HH.rolling(252,min_periods=200).max();X['off52']=CC/hi-1;X['al']=CC/LL.rolling(252,min_periods=200).min()-1
for k in(10,21,50,200):X[f'ext{k}']=CC/CC.rolling(k).mean()-1
adr=(HH/LL-1).rolling(20).mean();X['adr']=adr;X['ext50adr']=X['ext50']/adr;X['stopadr']=.08/adr
X['vol63']=lr.rolling(63).std();X['smooth']=s189/(lr.rolling(189,min_periods=150).std());X['dv']=np.log(dv);X['dvg']=(CC*VV).rolling(20).mean()/(CC*VV).rolling(120).mean()
X['ema21d']=CC/LL.ewm(span=21,adjust=False).mean()-1;X['daysince_hi']=HH.rolling(252,min_periods=200).apply(lambda a:len(a)-1-a.argmax(),raw=True)
X['rsline']=(CC.div(C['QQQ'],axis=0));X['rsline']=X['rsline']/X['rsline'].rolling(252,min_periods=200).max()-1
X['gap63']=(OO/CC.shift(1)-1).rolling(63).max();X['age']=CC.notna().cumsum()
lab=pd.Series({t:det[t].get('sth') for t in c_ if t in det and det[t].get('sth')});thm=pd.Series({t:det[t].get('sec') for t in c_ if t in det and det[t].get('sec')})
m63=ret(63).where(liq)
def grp(L,mn):
    g=m63[L.index].T.groupby(L).median().T;ct=m63[L.index].notna().T.groupby(L).sum().T;return g.where(ct>=mn).rank(axis=1,pct=True)
gi,gs=grp(lab,4),grp(thm,15)
Q=C['QQQ'];d=pd.read_pickle('../idx.pkl');vx=d['Close']['^VIX'].reindex(dates).ffill();v3=d['Close']['^VIX3M'].reindex(dates).ffill()
b50=(CC>CC.rolling(50).mean()).where(liq).mean(axis=1);b50=((CC>CC.rolling(50).mean())&liq).sum(axis=1)/liq.sum(axis=1)
M={'qext50':Q/Q.rolling(50).mean()-1,'qext200':Q/Q.rolling(200).mean()-1,'qr20':Q/Q.shift(20)-1,'vix':vx,'vixts':vx/v3,'b50':b50,'qdd':Q/Q.rolling(252).max()-1,'qvol':np.log(Q).diff().rolling(20).std()*16,
 'nsig':sig_all.groupby('date').size().reindex(dates).fillna(0).rolling(10).sum(),'spyq':(Q/C['SPY'])/(Q/C['SPY']).rolling(50).mean()-1}
A=sig_all.copy()
for k,x in X.items():
    a=x.to_numpy();cc={t:i for i,t in enumerate(x.columns)};A[k]=[a[pos_of[p],cc[t]] for p,t in zip(A.date,A.ticker)] if k!='al' else A.al
for k,x in M.items():A[k]=x.reindex(A.date).to_numpy()
A['ind']=[gi.at[p,lab[t]] if t in lab and lab[t] in gi.columns else np.nan for p,t in zip(A.date,A.ticker)]
A['thm']=[gs.at[p,thm[t]] if t in thm and thm[t] in gs.columns else np.nan for p,t in zip(A.date,A.ticker)]
def trade(p,t):
    i,j=pos_of[p],col[t]
    if i+1>=n or On[i+1,j]!=On[i+1,j]:return np.nan
    e=On[i+1,j];st=e*.92;h=e
    for k in range(i+1,n):
        if Cn[k,j]!=Cn[k,j]:continue
        if Ln[k,j]<=st:return (min(On[k,j],st) if k>i+1 else st)/e-1
        h=max(h,Cn[k,j])
        if Cn[k,j]<En[k,j] or Cn[k,j]<=h*.85:return (On[k+1,j] if k+1<n and On[k+1,j]==On[k+1,j] else Cn[k,j])/e-1
    return Cn[k,j]/e-1
A['ret']=[trade(p,t) for p,t in zip(A.date,A.ticker)];A['good']=good[[pos_of[p] for p in A.date]];A['reg']=reg[[pos_of[p] for p in A.date]]
A['cur']=~(A.ud>=1.4)&~(A.al<1.);A.to_pickle('A.pkl');print(A[A.cur].describe().T.round(3).to_string())
