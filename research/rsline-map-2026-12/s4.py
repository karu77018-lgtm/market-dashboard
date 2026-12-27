from study import *
P=(21,63,126,189,252)
rk={p:(C/C.shift(p)-1).where(liq).rank(axis=1,pct=True) for p in P}
def z(a): return sum(a)/len(a)
rk['63+126+189平均']=z([rk[63],rk[126],rk[189]]); rk['21+63平均']=z([rk[21],rk[63]]); rk['全期間平均']=z([rk[p] for p in P])
rk['全期間で80以上']=(sum((rk[p]>=.8).astype(int) for p in P)).where(liq)
rk['加速 21-189']=rk[21]-rk[189]; rk['加速 63-189']=rk[63]-rk[189]
print('5日内RS更新銘柄の中で、上位1/3 - 下位1/3 の平均リターン差(%) と 上位10%率(上/下). 差 全/前/後/地合いOK/停止, プラスの年')
for h in (20,60):
  F=(C.shift(-h)/C-1).where(liq); T=F.rank(axis=1,pct=True)>=.9
  for k,r in rk.items():
    o=[]
    for x in dates:
        s=nh5.loc[x]&F.loc[x].notna()&r.loc[x].notna()
        if s.sum()<15: continue
        a=r.loc[x][s].rank(pct=True,method='first'); f=F.loc[x][s];t=T.loc[x][s]
        up=a>2/3;dn=a<=1/3
        o.append((x,f[up].mean()-f[dn].mean(),f[up].median()-f[dn].median(),t[up].mean(),t[dn].mean(),q200[x]))
    o=pd.DataFrame(o,columns=['d','m','md','tu','td','on']).set_index('d');y=o.m.groupby(o.index.year).mean()
    g=lambda m:f'{o.m[m].mean()*100:+.2f}'
    print(h,f'{k:<14}',g(o.m.notna()),g(o.index<'2020'),g(o.index>='2020'),g(o.on),g(~o.on.astype(bool)),'中央値差',f'{o.md.mean()*100:+.2f}','上位10%率',f'{o.tu.mean():.0%}/{o.td.mean():.0%}',f'年{(y>0).sum()}/{len(y)}')
