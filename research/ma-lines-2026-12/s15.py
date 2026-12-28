from s9 import *
# 節目: 前5日終値が線の上 -> 当日安値が線に届く。以後10日で終値が線-1ATRを割らず / +1ATR先着。線を±ずらした偽の線と比較
pc=c.shift(1);tr=np.maximum(h-l,np.maximum((h-pc).abs(),(l-pc).abs()));atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
hlc=(h+l+c)/3
st=c.apply(pd.Series.first_valid_index);new=[t for t in c if st[t]>pd.Timestamp('2013-03-01')]
iv=((hlc*v).cumsum()/v.cumsum())
wkc=c.resample('W-FRI').last()
def wk(n):
  m=wkc.rolling(n).mean();x=m.reindex(idx.union(m.index)).ffill();return m.shift(1).reindex(pd.Index(idx.to_period('W-FRI').end_time.normalize())).set_axis(idx)
Ls={'8EMA':c.ewm(span=8,adjust=False).mean(),'21EMA':c.ewm(span=21,adjust=False).mean(),'安値21EMA':el,'50日線':s50,'10週線(先週確定)':wk(10),'30週線(先週確定)':wk(30),'150日線':s150,'200日線':s200,'上場来VWAP':iv.where(c.notna())[new].reindex(columns=c.columns)}
C_,H_,L_,A_=(x.values.astype(float) for x in(c,h,l,atr));n=len(idx);G=liq.values
def ev(Lv,mask):
  L=Lv.shift(1).values.astype(float) # 前日の線の値
  ab=(C_>Lv.values)
  p=np.ones_like(ab);
  for k in range(1,6): p[k:]&=ab[:-k]
  p[:6]=False
  E=p&(L_<=L)&(H_>=L)&mask;I,J=np.nonzero(E);m=I+20<n;I,J=I[m],J[m]
  x=L[I,J];a=A_[I,J];r=np.full(len(I),np.nan)
  done=np.zeros(len(I),bool)
  for k in range(0,20):
    cc=C_[I+k,J];up=(cc>=x+a)&~done;dn=(cc<=x-a)&~done;r[up]=1;r[dn]=0;done|=up|dn
  f=C_[I+20,J]/C_[I,J]-1
  return I,r,f
print('線に触れた後、終値が先に+1ATR(支えた) / -1ATR(割れた)。偽=線を上下に2,4,6%ずらした線の平均')
Fm=(c.shift(-20)/c-1).where(liq).mean(axis=1).values
for nm0,mask in(('全銘柄',G),('RS189上位20%',G&(rk>=.8).values)):
  print('##',nm0)
  for nm,L in Ls.items():
    I,r,f=ev(L,mask);P=[ev(L*(1+z),mask) for z in(-.06,-.04,-.02,.02,.04,.06)]
    pr=np.mean([np.nanmean(q[1]) for q in P]);pf_=np.mean([np.nanmean(q[2]-Fm[q[0]]) for q in P])
    y=idx[I].year<2020
    prh=[np.mean([np.nanmean(q[1][(idx[q[0]].year<2020)==b]) for q in P]) for b in(True,False)]
    print(f'{nm:<14} n{len(I):6d} 支え{np.nanmean(r):.1%} 偽{pr:.1%} 差{(np.nanmean(r)-pr)*100:+.1f}pt [前{(np.nanmean(r[y])-prh[0])*100:+.1f}/後{(np.nanmean(r[~y])-prh[1])*100:+.1f}] 20日後の全体差{np.nanmean(f-Fm[I])*100:+.2f} 偽{pf_*100:+.2f}')
# 上にいる/いない の差
print('線の上/下の20日後・60日後(全体との差, 5日おき)')
D=np.arange(260,n,5)
for nm,L in Ls.items():
  ab=(c>L).values&G&L.notna().values;be=(c<=L).values&G&L.notna().values;o_=[]
  for H in(20,60):
    F=(c.shift(-H)/c-1).where(liq).values;m=np.nanmean(F,axis=1)
    for q_ in(ab,be):
      z=[(idx[i].year<2020,np.nanmean(F[i][q_[i]])-m[i]) for i in D if i+H<n and q_[i].sum()>=5];z=np.array(z);o_.append(f'{z[:,1].mean()*100:+.2f}[{z[z[:,0]==1,1].mean()*100:+.2f}/{z[z[:,0]==0,1].mean()*100:+.2f}]')
  print(f'{nm:<14} 20日 上{o_[0]} 下{o_[1]} 60日 上{o_[2]} 下{o_[3]}')
