from s9 import *
O,L,Cc,E=(x.values.astype(float) for x in(o,l,c,el));n=len(idx)
rk9=rk>=.9;ext=c/c.rolling(10).mean()-1
sel=liq&tt&rk9&(dp>=.95)
hon=sel&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12)&(ud<1.4)&(c>=2*lo)
def sim(sig,gate=True):
  T=[];M=sig.values&(on.values[:,None] if gate else True)
  for j in np.flatnonzero(M.any(0)):
    free=-1
    for i in np.flatnonzero(M[:,j]):
      if i<=free or i+1>=n or i<260: continue
      e=O[i+1,j]
      if not e>0: continue
      st=e*.92;px=None;k=i+1
      while k<n:
        if k>i+1 and O[k,j]<=st: px=O[k,j];break
        if L[k,j]<=st: px=st;break
        if Cc[k,j]<E[k,j]:
          if k+1<n: k+=1;px=O[k,j]
          break
        k+=1
      free=k
      if px is not None and px==px: T.append((idx[i],c.columns[j],px/e-1))
  return pd.DataFrame(T,columns=['d','t','r'])
pf=lambda r:r[r>0].sum()/max(-r[r<0].sum(),1e-9)
def show(k,T):
  if len(T)<15: print(k,len(T));return
  a=T.d<'2020-07';y=T.groupby(T.d.dt.year).r.mean()
  s=T.r.sort_values(ascending=False);print(f'{k:<26} n{len(T):4d} 勝{(T.r>0).mean():.0%} 平均{T.r.mean()*100:+.2f} PF{pf(T.r):.2f} [前{pf(T.r[a]):.2f}/後{pf(T.r[~a]):.2f}] 年{(y>0).sum()}/{len(y)} 上位3%除くPF{pf(s.iloc[max(1,int(len(s)*.03)):]):.2f}')
if __name__=='__main__':
  print('— 本命に足す（本命は1銘柄1取引, 地合いOK）');B=sim(hon);show('本命',B)
  nh20=nh.rolling(20).max().fillna(0).astype(bool)
  X={'RS線更新5日内':nh5,'RS線更新20日内':nh20,'RS線高値3%内':rsl>=.97*rsl.rolling(252).max(),'52週高値5%内':K['52週高値5%内'],'急増20日内':K['出来高急増(5日内+2%&1.5倍)'].rolling(20).max().fillna(0).astype(bool),'ステージ2':st2,'UD1.0-1.4':ud>=1}
  for k,x in X.items():
    # 取引単位で分ける(選別の純粋な差)
    m=np.array([bool(x.at[d_,t]) for d_,t in zip(B.d,B.t)]);show(' あり '+k,B[m]);show(' なし '+k,B[~m])
    r=B.r.values;D=r[m].mean()-r[~m].mean() if 0<m.sum()<len(m) else np.nan
    rng_=np.random.default_rng(0);p=np.mean([abs(r[z].mean()-r[~z].mean())>=abs(D) for z in (rng_.permutation(m) for _ in range(2000))]) if D==D else np.nan
    print(f'   差{D*100:+.2f}pt 入替検定p={p:.2f}')
  print('— 広い候補(売買代金$20M以上)での重なり');b=tt&liq
  Z={'TT&RS80':b&(rk>=.8),'TT&RS線更新':b&nh5,'TT&RS線更新&RS80':b&nh5&(rk>=.8),'同&縮小':b&nh5&(rk>=.8)&K['値幅縮小'],'同&枯れ&縮小':b&nh5&(rk>=.8)&K['値幅縮小']&K['出来高枯れ'],'RS線更新なし&RS80&枯れ&縮小':b&~nh5&(rk>=.8)&K['値幅縮小']&K['出来高枯れ'],'RS80&2倍&枯れ&縮小':b&(rk>=.8)&K['値幅縮小']&K['出来高枯れ']&K['安値から2倍'],'RS線更新&RS80&2倍':b&nh5&(rk>=.8)&K['安値から2倍'],'同&枯れ&縮小 ':b&nh5&(rk>=.8)&K['安値から2倍']&K['値幅縮小']&K['出来高枯れ'],'RS線更新&集積&急増':b&nh5&K['集積(UD>=1.2)']&K['出来高急増(5日内+2%&1.5倍)']}
  for k,s in Z.items(): show(k,sim(s))
  print('— 停止中');
  for k in ('TT&RS線更新&RS80','同&枯れ&縮小'): show(k,sim(Z[k]&pd.DataFrame(np.repeat(~on.values[:,None],c.shape[1],1),idx,c.columns),False))
  x=idx[-1];core=['TT','RS線更新','RS189>=80','集積(UD>=1.2)','出来高枯れ','値幅縮小','安値から2倍'];N=sum(K[k].loc[x].astype(int) for k in core);print(N.value_counts().sort_index().to_dict());print(N[N>=6]);print('4点',list(c.columns[(tt&nh5&(rk>=.8)&K['値幅縮小']&K['出来高枯れ']).loc[x]&liq.loc[x]]))
