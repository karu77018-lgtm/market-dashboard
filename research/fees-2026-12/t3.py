from e2 import *
import time,itertools
t=time.time();e,_=go();[go() for _ in range(20)];print('ms',(time.time()-t)/20*1000)
def L(n,**k):
    e,x=go(**k);print(f"{n:26}",np.round(st(e),1),'手数料%.1f%% 注文%.0f TQ%.0f'%(x[0]*100,x[1],x[5]))
L('新基準(10%)')
for d in(.05,.1,.15,.2,.25,.3):L(f'比率変更でも{d:.0%}未満は見送り',force=False,drift=d)
def step(w,s):return np.round(w/s)*s
L('目標50%刻み',WT=step(W,.5));
def hyst(x):  # 目標が下がる時は即、上がる時は2日続いたら
    o=x.copy()
    for i in range(1,len(x)):o[i]=x[i] if x[i]<=o[i-1] else min(x[i],max(o[i-1],x[i-1]))
    return o
L('上げは1日確認',WT=hyst(W))
# 3%境目のちらつき防止
sh=SH0.copy();c=.75 if near[0]>=-.03 else 1.
for i in range(N):
    if near[i]>=-.03:c=.75
    elif near[i]<-.05:c=1.
    sh[i]=1. if FULL[i] else 0. if GOOD[i] else c
L('75→100は-5%を割ってから',SH=sh)
print('--- 全組み合わせ')
def SZ(n,b,c):return np.where(near>=-c,n,b)
def SHf(w,c):return np.where(FULL,1.,np.where(GOOD,0.,np.where(near>=-c,w,1.)))
P=dict(sn=(1/12,1/8,1/6),sb=(1/6,.2,.25,.3),sc=(.015,.02,.025),w=(.5,.75,1.),wc=(.02,.03,.04),stop=(.06,.08,.10),trail=(.12,.15,.2),vc=(.9,99),adds=((.1,.2),(.08,.16),(.12,.24)),cap=(.4,.5),wt=(0,1))
A=list(itertools.product(*P.values()));print(len(A));rg=np.random.default_rng(3);sel=[A[i] for i in rg.choice(len(A),6000,replace=False)]
cur=(1/12,.2,.02,.75,.03,.08,.15,.9,(.1,.2),.4,0);sel=[cur]+[x for x in sel if x!=cur]
def cfg(x):return dict(SZ=SZ(*x[:3]),SH=SHf(*x[3:5]),stop=x[5],trail=x[6],vcmax=x[7],a1=x[8][0],a2=x[8][1],cap=x[9],WT=Wc if x[10] else W)
rows=[]
for x in sel:
    e,_=go(**cfg(x));a=e[:'2020-12-31'];b=e['2020-12-31':];rows.append((*x[:8],x[8][0],*x[9:],*st(e),(a/a.cummax()-1).min()*100,(b/b.cummax()-1).min()*100))
R=pd.DataFrame(rows,columns=[*P,'cagr','dd','h1','h2','d1','d2']);R.to_pickle('R.pkl');c=R.iloc[0];print(c.round(2).to_dict(),round(time.time()-t))
print('分布 年率',R.cagr.quantile([.05,.25,.5,.75,.95,1]).round(1).tolist(),'今の順位',(R.cagr>c.cagr).mean().round(3),'前半順位',(R.h1>c.h1).mean().round(3),'後半順位',(R.h2>c.h2).mean().round(3),'前後の順位相関',R.h1.corr(R.h2,method='spearman').round(2))
for lim in(-99,-33):
    for s,o,ds in(('h1','h2','d1'),('h2','h1','d2')):
        q=R[R[ds]>=(c[ds] if lim>-99 else -99)];top=q.nlargest(20,s)
        print('DD条件' if lim>-99 else '条件なし',s,'で選んだ上位20→',o,'平均',top[o].mean().round(1),'今',round(c[o],1),'全体中央',R[o].median().round(1),'勝',(top[o]>c[o]).mean())
g=R[(R.h1>c.h1)&(R.h2>c.h2)&(R.d1>=c.d1)&(R.d2>=c.d2)];print('両期間とも年率・下落で勝つ',len(g));print(g.sort_values('cagr',ascending=False).head(8).round(2).to_string())
for k in P:print(k,R.groupby(k if k!='adds' else 'adds')[['cagr','h1','h2','dd']].mean().round(1).to_dict('index'))
