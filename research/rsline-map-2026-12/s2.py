from study import *
from scipy.stats import spearmanr
sec=pd.Series(json.load(open(R+'seed/sector-map.json'))['sectors']).reindex(C.columns)
ind=pd.Series(json.load(open(R+'scripts/industry_map.json'))).reindex(C.columns)
vol=C.pct_change(fill_method=None).rolling(63).std().where(liq); hv=vol.rank(axis=1,pct=True)>=.5
DEF=sec.isin(['Utilities','Consumer Defensive','Real Estate','Energy','Healthcare','Financial Services'])
grow=pd.DataFrame(np.tile((~DEF&sec.notna()).values,(len(C),1)),C.index,C.columns)
# --- events
ma50=q.rolling(50).mean(); ev=[];i=252;idx=C.index
peak=q.rolling(252).max()
ind_dd=qoff>.10; ing=False
for x in idx[252:]:
    if not ing and ind_dd[x] and q[x]<ma50[x] and (not ev or (x-ev[-1][1]).days>60): ing=True;lo=x
    if ing:
        if q[x]<q[lo]: lo=x
        if q[x]>ma50[x]: ev.append((lo,x));ing=False
print('events low / 50日線回復',[(str(a.date()),str(b.date())) for a,b in ev])
def tab(ds,title,h):
    F=(C.shift(-h)/C-1).where(liq); T=F.rank(axis=1,pct=True)
    sets={'NH5':nh5,'近接3%':near,'NH5高ボラ':nh5&hv,'高ボラ全体':liq&hv,'NH5景気敏感セクター':nh5&grow,'景気敏感全体':liq&grow,'NH5&株価-5%下':nh5&(poff>.05),'RS189上位20%':liq&(r189>=.8),'RS189上位20%NH5なし':liq&(r189>=.8)&~nh5}
    print('\n',title,h,'日後')
    for k,S in sets.items():
        r=[];t=[];n=[]
        for x in ds:
            f=F.loc[x]; 
            if f.notna().sum()<100: continue
            s=S.loc[x]&f.notna()
            if s.sum()<5: continue
            r.append(f[s].median()-f.median());t.append((T.loc[x][s]>=.9).mean());n.append(int(s.sum()))
        print(f'{k:<18} 件{len(r)} n{np.mean(n):.0f} 差平均{np.mean(r):+.1%} 勝{sum(np.array(r)>0)} 上位10%率{np.mean(t):.1%} |',' '.join(f'{v*100:+.0f}' for v in r))
for h in (30,60,120):
    tab([a for a,b in ev],'底の日(後知恵)',h); tab([b for a,b in ev],'QQQ50日線回復日',h)
# reverse look: of top decile winners 120d after low, share that had RSL near before
F=(C.shift(-120)/C-1).where(liq)
for a,b in ev:
    f=F.loc[a].dropna()
    if len(f)<100: continue
    w=f[f.rank(pct=True)>=.9].index
    e=nh.loc[:a].tail(20).any(); m=(off.loc[a]<=.05)
    print(a.date(),'その後の上位10%のうち 底まで20日内RS更新',f'{e[w].mean():.0%}(全体{e[f.index].mean():.0%})','底でRS5%内',f'{m[w].mean():.0%}(全体{m[f.index].mean():.0%})')
# --- market level
sh=(nh5.sum(axis=1)/liq.sum(axis=1)).loc[dates[0]:]; nl=((rsl<=rsl.rolling(252,min_periods=252).min()*1.000001)&liq); nl5=nl.rolling(5).max().astype(bool)&liq
sl=(nl5.sum(axis=1)/liq.sum(axis=1)).loc[dates[0]:]; pn=((poff<=1e-6)&liq); ps=((pn.rolling(5).max().astype(bool)&liq).sum(axis=1)/liq.sum(axis=1)).loc[dates[0]:]
gsh=((nh5&grow).sum(axis=1)/(liq&grow).sum(axis=1)).loc[dates[0]:]
print('\nNH5比率 分位',sh.quantile([.05,.25,.5,.75,.95]).round(3).to_dict())
G={'NH5比率':sh,'NH-NL':sh-sl,'NL5比率':sl,'景気敏感NH5':gsh,'20日変化':sh.diff(20),'RS高値-株価高値':sh-ps}
ds=pd.DatetimeIndex(dates)
for h in (20,60):
    f=(q.shift(-h)/q-1)
    for k,s in G.items():
        o=[]
        for lab,m in {'前':ds<'2020','後':ds>='2020','QQQ-5%超下':(qoff.reindex(ds)>.05).values}.items():
            z=pd.concat([s.reindex(ds[m]),f.reindex(ds[m])],axis=1).dropna();o.append(f'{lab}{spearmanr(z.iloc[:,0],z.iloc[:,1])[0]:+.2f}')
        print(f'QQQ{h}日後 順位相関 {k:<10}',*o)
# --- group level
def grp(lab,mn,h):
    F=(C.shift(-h)/C-1).where(liq); r63=(C/C.shift(63)-1).where(liq)
    out=[]
    for x in dates:
        L=lab[liq.loc[x]&F.loc[x].notna()&lab.notna()]
        if len(L)<100: continue
        g=pd.DataFrame({'g':L,'nh':nh5.loc[x][L.index].astype(float),'near':near.loc[x][L.index].astype(float),'r':r63.loc[x][L.index],'f':F.loc[x][L.index]}).groupby('g').agg(n=('f','size'),nh=('nh','mean'),near=('near','mean'),r=('r','median'),f=('f','median'))
        g=g[g.n>=mn]
        if len(g)<6: continue
        g['x']=g.f-g.f.mean()
        k=max(2,round(len(g)*.2))
        old=None
        p=dates[dates.index(x)-4] if dates.index(x)>=4 else None
        if p is not None:
            LL=lab[liq.loc[p]&lab.notna()]; pn_=nh5.loc[p][LL.index].groupby(LL).mean(); g['d']=g.nh-pn_.reindex(g.index)
        else: g['d']=np.nan
        rr={c:(g.nlargest(k,c).x.mean() if g[c].notna().any() else np.nan) for c in ('nh','near','r','d')}
        rr.update({c+'_ic':g[c].corr(g.f,method='spearman') for c in ('nh','near','r','d')})
        out.append(dict(date=x,**rr))
    o=pd.DataFrame(out).set_index('date')
    w=(qoff.reindex(o.index)>.05)
    print(f'\n業種 min{mn} {h}日後 上位2割の業種の超過(平均)')
    for c,nm in (('nh','RS更新率'),('near','RS近接率'),('d','更新率20日変化'),('r','63日騰落')):
        print(f'{nm:<10}',*(f'{a}{o[c][m].mean():+.2%}/IC{o[c+"_ic"][m].mean():+.3f}' for a,m in {'全':o.index>'2000','前':o.index<'2020','後':o.index>='2020','悪い時':w.values,'悪い時前':w.values&(o.index<'2020'),'悪い時後':w.values&(o.index>='2020')}.items()))
for lab,mn in ((sec,15),(ind,8)):
    for h in (20,60): grp(lab,mn,h)
# --- now
x=C.index[-1];print('\n',x.date(),'QQQ off',round(qoff[x],3),'200上',q200[x],'liq',int(liq.loc[x].sum()),'NH5',int(nh5.loc[x].sum()),'near',int(near.loc[x].sum()),'今日',int(nh.loc[x].sum()),'比率',round(sh[x],3),'分位',round((sh<=sh[x]).mean(),2),'NL5',round(sl[x],3))
print(sh.iloc[::-5][:14].round(3).to_dict())
for lab in (sec,ind):
    L=lab[liq.loc[x]&lab.notna()];g=pd.DataFrame({'n':L.groupby(L).size(),'nh':nh5.loc[x][L.index].groupby(L).sum(),'near':near.loc[x][L.index].groupby(L).sum()});g=g[g.n>=8];g['rate']=g.nh/g.n;print(g.sort_values('rate',ascending=False).head(12).round(2))
z=nh5.loc[x]&(poff.loc[x]>.02);print('株価未更新でRS更新',int(z.sum()),list(z[z].index)[:40])
