from study import *
sec=pd.Series(json.load(open(R+'seed/sector-map.json'))['sectors']).reindex(C.columns)
q50=q>q.rolling(50).mean(); on=q200
idx=C.index
# 再開/停止からの日数
grp=(on!=on.shift()).cumsum(); age=on.groupby(grp).cumcount()+1
up50=(C>C.rolling(50).mean()).where(liq); br=(up50==1).sum(axis=1)/liq.sum(axis=1)
REG={'200上・50上':on&q50,'200上・50下':on&~q50,'200下・50上':~on&q50,'200下・50下':~on&~q50,
 '再開60日以内':on&(age<=60),'再開60日超':on&(age>60),'停止20日以内':~on&(age<=20),'停止20日超':~on&(age>20),
 '50日線上の銘柄<40%':br<.4,'40-60%':(br>=.4)&(br<.6),'>=60%':br>=.6}
r63=(C/C.shift(63)-1).where(liq).rank(axis=1,pct=True)
for h in (20,60):
  F=(C.shift(-h)/C-1).where(liq);T=F.rank(axis=1,pct=True)>=.9
  print(f'\n{h}日後: 更新(5日)の平均-全体平均 [前/後] 勝ち年 | 絶対平均 | 上位10%率 || 更新内RS63上位1/3-下位1/3 [前/後]')
  for k,m in REG.items():
    a=[]
    for x in dates:
        if not m.get(x,False) or F.loc[x].notna().sum()<100: continue
        s=nh5.loc[x]&F.loc[x].notna()
        if s.sum()<10: continue
        f=F.loc[x];z=r63.loc[x][s].rank(pct=True,method='first')
        a.append((x,f[s].mean()-f.mean(),f[s].mean(),T.loc[x][s].mean(),f[s][z>2/3].mean()-f[s][z<=1/3].mean()))
    a=pd.DataFrame(a,columns=list('dmato')).set_index('d');e=a.index<'2020';y=a.m.groupby(a.index.year).mean()
    P=lambda v:f'{v*100:+.1f}'
    print(f'{k:<16} 日{len(a):3d}',P(a.m.mean()),f'[{P(a.m[e].mean())}/{P(a.m[~e].mean())}] {(y>0).sum()}/{len(y)} | {P(a.a.mean())} | {a.t.mean():.0%} || {P(a.o.mean())} [{P(a.o[e].mean())}/{P(a.o[~e].mean())}]')
# 更新の中身 -> 地合い
off_=sec.isin(['Technology','Consumer Cyclical','Communication Services','Industrials','Basic Materials']);de=sec.isin(['Utilities','Consumer Defensive','Healthcare','Real Estate'])
def rate(M): 
    M=M[M].index; return nh5[M].sum(axis=1)/liq[M].sum(axis=1)
R1=pd.DataFrame({'攻め率':rate(off_),'守り率':rate(de),'テック率':rate(sec=='Technology')});R1['攻め-守り']=(R1.攻め率-R1.守り率).rolling(5).mean();R1['テック-守り']=(R1.テック率-R1.守り率).rolling(5).mean()
print('\n攻め-守り の三分位 -> QQQ20/60日後 平均,勝率,  60日以内最大下げ平均')
ds=pd.DatetimeIndex(dates)
fmin=pd.concat([q.shift(-i) for i in range(1,61)],axis=1).min(axis=1)/q-1
for c in ('攻め-守り','テック-守り'):
  for rn,m in {'全':on|~on,'前':pd.Series(idx<'2020',idx),'後':pd.Series(idx>='2020',idx),'200上':on,'200下':~on}.items():
    s=R1[c].reindex(ds)[m.reindex(ds).values].dropna(); b=R1[c].reindex(ds).quantile([1/3,2/3]).values
    o=[]
    for nm,z in (('守り優勢',s<=b[0]),('中間',(s>b[0])&(s<=b[1])),('攻め優勢',s>b[1])):
        d=s[z].index; o.append(nm+f'({len(d)}) '+' '.join(f'{(q.shift(-h)/q-1).reindex(d).mean():+.1%},{((q.shift(-h)/q-1).reindex(d).dropna()>0).mean():.0%}' for h in (20,60))+f' DD{fmin.reindex(d).mean():.1%}')
    print(c,rn,' / '.join(o))
print(R1.tail(1).round(3).T, 'pct',(R1['攻め-守り'].reindex(ds)<=R1['攻め-守り'].iloc[-1]).mean(),(R1['テック-守り'].reindex(ds)<=R1['テック-守り'].iloc[-1]).mean())
print('今: 200上',on.iloc[-1],'50上',q50.iloc[-1],'日数',age.iloc[-1],'breadth',round(br.iloc[-1],2))
# 今に似た: 更新率<=3% x 地合い
sh=nh5.sum(axis=1)/liq.sum(axis=1)
for nm,m in {'<=3% 200上':(sh<=.03)&on,'<=3% 200下':(sh<=.03)&~on,'>=10% 200上':(sh>=.1)&on,'>=10% 200下':(sh>=.1)&~on}.items():
    o=[]
    for x in m[m].index[m[m].index>idx[260]]:
        i=idx.get_loc(x)
        if not o or i-o[-1]>20:o.append(i)
    print(nm,'回',len(o),*(f'{h}日 {np.mean([q.iloc[i+h]/q.iloc[i]-1 for i in o if i+h<len(q)]):+.1%} 勝{np.mean([q.iloc[i+h]>q.iloc[i] for i in o if i+h<len(q)]):.0%}' for h in (20,60)),[str(idx[i].date()) for i in o][-6:])
