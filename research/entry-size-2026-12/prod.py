import sys;sys.path.insert(0,'/home/claude/market-dashboard/scripts')
from eng import *
import track_portfolio as tp,swing_allocation as sa
from types import SimpleNamespace
s=sig();near=QC/pd.Series(QC).rolling(252).max().to_numpy()-1
D=[str(d.date()) for d in idx];TK=sorted({T[j] for j in np.where(s.any(0))[0]})
fr=pd.concat([pd.DataFrame(dict(ticker=t,date=idx,open=O[:,T.index(t)],low=L[:,T.index(t)],close=C[:,T.index(t)])).dropna() for t in TK])
qq_={d:dict(open=QO[i],close=QC[i]) for i,d in enumerate(D)};fund={d:dict(open=FO[i],close=FC[i]) for i,d in enumerate(D)}
tp.EFFECTIVE_DATE=tp.GUARD_DATE='2000-01-01'
def run(new,sleeve,start='2015-01-01'):
    tp.SIZE_FROM='2000-01-01' if new else '2100-01-01';sa_=sa.SIZE_FROM;sa.SIZE_FROM='2000-01-01'
    ses={}
    for i,d in enumerate(D):
        if d<'2014-12-20':continue
        ses[d]=dict(regime='on' if REG[i] else 'off',best=[dict(t=T[j],r189=float(Z['r189'][i,j])) for j in np.where(s[i])[0]],qqq_pct=int(SHARE[i]*100) if sleeve else 0,size=sa.entry_weight(d,near[i]))
    sa.SIZE_FROM=sa_;st0=[d for d in D if d>=start][0];pf=tp.new_portfolio(st0);tp.advance(pf,ses,fr,qq_,D[-1],fund=fund)
    e=pd.Series([x[1] for x in pf['equity']],index=pd.to_datetime([x[0] for x in pf['equity']]));return e,pf
R={}
for new in(0,1):
    for sl in(0,1):
        e,pf=run(new,sl);R[new,sl]=e;c=pf['closed'];print('新' if new else '今','枠込' if sl else '株だけ',np.round(three(e),1),'売買',len(c),'勝率',round(np.mean([x['pnl']>0 for x in c])*100),flush=True)
y=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(1)
print(pd.DataFrame({'今 株':y(R[0,0]),'新 株':y(R[1,0]),'今 枠込':y(R[0,1]),'新 枠込':y(R[1,1])}).T.to_string())
