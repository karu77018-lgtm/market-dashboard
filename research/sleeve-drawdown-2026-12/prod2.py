import sys;sys.path.insert(0,'/home/claude/market-dashboard/scripts')
from eng import *
import track_portfolio as tp,swing_allocation as sa
s=sig();near=QC/pd.Series(QC).rolling(252).max().to_numpy()-1
D=[str(d.date()) for d in idx];TK=sorted({T[j] for j in np.where(s.any(0))[0]})
fr=pd.concat([pd.DataFrame(dict(ticker=t,date=idx,open=O[:,T.index(t)],low=L[:,T.index(t)],close=C[:,T.index(t)])).dropna() for t in TK])
qq_={d:dict(open=QO[i],close=QC[i]) for i,d in enumerate(D)};fund={d:dict(open=FO[i],close=FC[i]) for i,d in enumerate(D)}
tp.EFFECTIVE_DATE=tp.GUARD_DATE=sa.EFFECTIVE_DATE=tp.SIZE_FROM=sa.SIZE_FROM=sa.SLEEVE_0_FROM='2000-01-01'
def run(new):
    sa.DD_FROM='2000-01-01' if new else '2100-01-01';ses={}
    for i,d in enumerate(D):
        if d<'2014-12-20':continue
        p=100 if FULL[i] else 0 if GOOD[i] else sa.weak_share(d,near[i])
        ses[d]=dict(regime='on' if REG[i] else 'off',best=[dict(t=T[j],r189=float(Z['r189'][i,j])) for j in np.where(s[i])[0]],qqq_pct=p,size=sa.entry_weight(d,near[i]))
    pf=tp.new_portfolio([d for d in D if d>='2015-01-01'][0]);tp.advance(pf,ses,fr,qq_,D[-1],fund=fund)
    return pd.Series([x[1] for x in pf['equity']],index=pd.to_datetime([x[0] for x in pf['equity']])),pf
R={}
for new in(0,1):
    e,pf=run(new);R[new]=e;dd=e/e.cummax()-1;print('変更後' if new else '変更前',np.round(three(e),1),'−20%より深い日',int((dd<-.2).sum()),'最悪252日',round((e/e.shift(252)-1).min()*100,1),'売買',len(pf['closed']),'株の最大比率',flush=True)
y=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(0);yd=lambda x:x.groupby(x.index.year).apply(lambda z:(z/z.cummax()-1).min()*100).round(0)
print(pd.DataFrame({'前':y(R[0]),'後':y(R[1]),'前DD':yd(R[0]),'後DD':yd(R[1])}).T.to_string())
