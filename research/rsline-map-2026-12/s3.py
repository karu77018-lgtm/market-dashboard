from study import *
idx=C.index
on=q200; days=list(idx[260:])
# 再開日: 直前20日のうち15日以上200日線下 → 上回った初日
re_=[];
for i in range(280,len(idx)):
    if on.iloc[i] and not on.iloc[i-1] and (~on.iloc[i-20:i]).sum()>=15 and (not re_ or i-re_[-1]>40): re_.append(i)
print('再開',[str(idx[i].date()) for i in re_])
cnt40=nh.rolling(40).sum(); hiVol=C.pct_change(fill_method=None).rolling(63).std().where(liq).rank(axis=1,pct=True)>=.5
tt=liq&(C>C.rolling(50).mean())&(C.rolling(50).mean()>C.rolling(200).mean())&(r189>=.8)
S={'強い銘柄(TT&RS189上位20%)':tt,'└停止中40日にRS更新あり':tt&(cnt40>=1),'└更新なし':tt&(cnt40==0),'└更新5日以上':tt&(cnt40>=5),'RS更新あり(強さ不問)':liq&(cnt40>=1),'RS更新あり&高ボラ':liq&(cnt40>=1)&hiVol}
for h in (20,60,120):
    F=(C.shift(-h)/C-1).where(liq); print(h,'日後')
    for k,s in S.items():
        r=[];n=[];t=[]
        for i in re_:
            f=F.iloc[i]
            if f.notna().sum()<100: continue
            m=s.iloc[i]&f.notna()
            if m.sum()<3: continue
            r.append(f[m].mean()-f.mean());n.append(m.sum());t.append((f.rank(pct=True)[m]>=.9).mean())
        print(f'  {k:<20} n{np.mean(n):.0f} 平均差{np.mean(r):+.1%} 勝{sum(np.array(r)>0)}/{len(r)} 上位10%率{np.mean(t):.0%}',' '.join(f'{v*100:+.0f}' for v in r))
# 持続(全期間) : 強い銘柄の中で60日の更新日数
c60=nh.rolling(60).sum()
for rn,m in {'地合いOK':on,'停止中':~on}.items():
  for h in (20,60):
    F=(C.shift(-h)/C-1).where(liq);o={}
    for x in dates:
        if not m[x] or F.loc[x].notna().sum()<100: continue
        b=tt.loc[x]&F.loc[x].notna(); base=F.loc[x][b].mean()
        for lab,a,z in (('0日',0,0),('1-4日',1,4),('5-14日',5,14),('15日+',15,99)):
            s=b&c60.loc[x].between(a,z)
            if s.sum()>=3: o.setdefault(lab,[]).append((x.year<2020,F.loc[x][s].mean()-base))
    print(rn,h,{k:' '.join(f'{np.mean([v for p,v in w if p in y]):+.2%}' for y in ((True,False),(True,),(False,))) for k,w in o.items()})
# 少ない時/多い時の後
sh=(nh5.sum(axis=1)/liq.sum(axis=1)).iloc[260:]
def runs(m,gap=20):
    o=[]
    for x in m[m].index:
        i=idx.get_loc(x)
        if not o or i-o[-1]>gap: o.append(i)
    return o
for nm,m in {'3%以下':sh<=.03,'2.5%以下':sh<=.025,'15%以上':sh>=.15}.items():
    ev=runs(m)
    for tn,sel in {'全':ev,'前':[i for i in ev if idx[i].year<2020],'後':[i for i in ev if idx[i].year>=2020]}.items():
        print(nm,tn,'回',len(sel),*(f'QQQ{h}日後 平均{np.nanmean([q.iloc[i+h]/q.iloc[i]-1 for i in sel if i+h<len(q)] or [np.nan]):+.1%} 勝{np.mean([q.iloc[i+h]>q.iloc[i] for i in sel if i+h<len(q)] or [np.nan]):.0%}' for h in (20,60)))
print('基準',*(f'{h}: {(q.shift(-h)/q-1).iloc[260:].mean():+.1%} {((q.shift(-h)/q-1).iloc[260:].dropna()>0).mean():.0%}' for h in (20,60)))
print('3%以下の日',[str(idx[i].date()) for i in runs(sh<=.03)][-15:])
print((spy.iloc[-1]/spy.rolling(252).max().iloc[-1]-1),spy.iloc[-1]>spy.rolling(200).mean().iloc[-1],spy.pct_change(5).iloc[-1],q.pct_change(5).iloc[-1],(q/q.rolling(200).mean()-1).iloc[-1])
print(sh.tail(25).round(3).to_dict())
x=idx[-1]
sec=pd.Series(json.load(open(R+'seed/sector-map.json'))['sectors']).reindex(C.columns);ind=pd.Series(json.load(open(R+'scripts/industry_map.json'))).reindex(C.columns)
for w in (5,20,60):
    u=nh.tail(w).any()&liq.loc[x]; g=pd.DataFrame({'n':liq.loc[x].groupby(sec).sum(),'u':u.groupby(sec).sum()});print(w,int(u.sum()),(g.u/g.n).round(2).sort_values(ascending=False).to_dict())
l=pd.DataFrame({'off':off.loc[x],'poff':poff.loc[x],'rs':r189.loc[x],'c60':c60.loc[x],'dv':dv.loc[x]/1e6,'ind':ind})[near.loc[x]];l=l[l.rs>=.8].sort_values('c60',ascending=False);print(len(l));print(l.head(30).round(3).to_string())
