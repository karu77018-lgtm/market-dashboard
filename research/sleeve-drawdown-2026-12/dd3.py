import sys;sys.path.insert(0,'/home/claude/market-dashboard/scripts')
from dd2 import *
Q=ff.qc;s=lambda n:Q.rolling(n).mean();hi=Q.rolling(252,min_periods=100).max();dist=(1-Q/hi).to_numpy();r=Q.pct_change();T_=pd.Series(TC,index=Lx);tv=lambda n:(T_.pct_change().rolling(n).std()*np.sqrt(252)).to_numpy()
e21=Q.ewm(span=21,adjust=False).mean();VX=ff.vix
R=[];add=lambda nm,m,**k:R.append(meas(nm,W0*np.where(FULL_,1,m) if k.pop('keepfull',True) else W0*m,**k))
one=np.ones(len(Lx));add('今',one)
for c in(.95,.9,.85,.8,.75,.7,.6,.5):R.append(meas(f'素朴 枠×{c}',W0*c))
for x in(.005,.01,.02,.03):
    for m in(0,.5,.75):add(f'QQQ高値{x:.1%}内→×{m}',np.where(dist<=x,m,1))
for a,b in((.02,.05),(.03,.08),(.05,.1),(.05,.15)):
    for m in(0,.5):add(f'高値から{a:.0%}〜{b:.0%}下→×{m}',np.where((dist>a)&(dist<=b),m,1))
for n,l in((20,s(20)),(50,s(50)),(100,s(100))):
    for m in(0,.5):add(f'QQQ<{n}日線→×{m}',np.where(Q<l,m,1))
for v in(.5,.6,.7,.8):
    for n in(10,20,60):add(f'ボラ上限{v:.0%}({n}日)',np.minimum(1,v/tv(n)))
def er(n):return ((Q/Q.shift(n)-1).abs()/r.abs().rolling(n).sum()).to_numpy()
for n in(20,40,60,100):
    for c in(.05,.1,.15):add(f'もみ合い ER{n}<{c}→×0.5',np.where(er(n)<c,.5,1))
nv=pd.Series(nav(W0)[1],index=Lx)
for n in(20,50,100,200):
    for m in(0,.5):add(f'枠の成績<{n}日平均→×{m}',np.where(nv<nv.rolling(n).mean(),m,1))
for d in(.1,.15,.2):add(f'枠の成績が高値−{d:.0%}超→×0.5',np.where(nv/nv.rolling(120,min_periods=1).max()-1<-d,.5,1))
for c in(20,25,30):add(f'VIX>{c}→×0.5',np.where(VX>c,.5,1))
for n in(5,10):add(f'VIX {n}日で+25%→×0.5',np.where(VX/VX.shift(n)-1>.25,.5,1))
# 大底フル
import tqqq_rule
for m in(0,.5,.75):R.append(meas(f'大底フルの日×{m}',np.where(FULL_,W0*m,W0)))
D=pd.DataFrame(R).set_index('nm')
nv_=D[D.index.str.startswith('素朴')|(D.index=='今')].sort_values('dd5')
# 同じdd5/ulcerの「素朴に減らした枠」に対する年率の上乗せ
for k in('dd5','ulcer','dd'):
    x=nv_[k].abs().to_numpy();o=np.argsort(x);D['x_'+k]=D.cagr-np.interp(D[k].abs(),x[o],nv_.cagr.to_numpy()[o])
pd.set_option('display.width',300,'display.max_columns',40,'display.max_rows',200);print(D.round(1).to_string());D.to_pickle('dd3.pkl')
