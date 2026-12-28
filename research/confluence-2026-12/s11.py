from s10 import *
nh10=nh.rolling(10).max().fillna(0).astype(bool);nh20=nh.rolling(20).max().fillna(0).astype(bool)
gap=rsl/rsl.rolling(252).max()-1
base={'本命':hon,'本命(UD/2倍なし)':sel&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12),
'選定+縮小のみ':sel&K['値幅縮小'],'選定+枯れのみ':sel&K['出来高枯れ'],'選定のみ':sel,
'代金上位10%・RS上位10%で本命型':liq&tt&rk9&(dp>=.9)&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12)&(ud<1.4)&(c>=2*lo),
'代金上位20%・RS上位20%で本命型':liq&tt&(rk>=.8)&(dp>=.8)&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12)&(ud<1.4)&(c>=2*lo),
'代金上位5%以外で本命型':liq&tt&rk9&(dp<.95)&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12)&(ud<1.4)&(c>=2*lo)}
rg=np.random.default_rng(3)
for k,s in base.items():
  B=sim(s);print('\n##',k);
  for nm,x in {'5日':nh5,'10日':nh10,'20日':nh20,'3%内':gap>=-.03,'5%内':gap>=-.05}.items():
    m=np.array([bool(x.at[a,t]) for a,t in zip(B.d,B.t)]);a,b=B[m],B[~m]
    # 日付単位の塊で再抽出(同月)
    mo=B.d.dt.to_period('Q').astype(str).values;u=np.unique(mo);ix={z:np.flatnonzero(mo==z) for z in u};D=[]
    for _ in range(1000):
      i=np.concatenate([ix[z] for z in rg.choice(u,len(u))]);mm=m[i];rr=B.r.values[i]
      if 0<mm.sum()<len(mm): D.append(rr[mm].mean()-rr[~mm].mean())
    e=a.d<'2020-07';f=b.d<'2020-07'
    print(f'{nm:<4} あり n{len(a):4d} 平均{a.r.mean()*100:+.2f} PF{pf(a.r):.2f}[{pf(a.r[e]):.2f}/{pf(a.r[~e]):.2f}] なし n{len(b):5d} 平均{b.r.mean()*100:+.2f} PF{pf(b.r):.2f}[{pf(b.r[f]):.2f}/{pf(b.r[~f]):.2f}] 差90%[{np.quantile(D,.05)*100:+.1f},{np.quantile(D,.95)*100:+.1f}]')
B=sim(hon);m=np.array([bool(nh5.at[a,t]) for a,t in zip(B.d,B.t)]);print(B[m].sort_values('r',ascending=False).round(3).to_string())
