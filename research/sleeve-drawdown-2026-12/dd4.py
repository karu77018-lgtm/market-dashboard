import sys;sys.path.insert(0,'/home/claude/market-dashboard/scripts')
from dd2 import *
Q=ff.qc;hi=Q.rolling(252,min_periods=100).max();dist=(1-Q/hi).to_numpy();VX=ff.vix;vsp=lambda n:(VX/VX.shift(n)-1).to_numpy()
R=[];one=np.ones(len(Lx));fm=lambda m:W0*np.where(FULL_,1,m)
hold=lambda x,k:pd.Series(x).rolling(k,min_periods=1).max().to_numpy()>0
for c in(1,.9,.8,.7,.6,.5):R.append(meas('今' if c==1 else f'素朴×{c}',W0*c))
for x in(.015,.02,.025,.03,.035,.04,.05):
    for m in(.33,.5,.67):R.append(meas(f'高値{x:.1%}内×{m}',fm(np.where(dist<=x,m,1))))
R.append(meas('高値1%内×.33・3%内×.67',fm(np.where(dist<=.01,.33,np.where(dist<=.03,.67,1)))))
for n in(3,5,7,10):
    for c in(.15,.2,.25,.3,.4):
        for k in(1,5):R.append(meas(f'VIX{n}日+{c:.0%}→×.5 {k}日間',fm(np.where(hold(vsp(n)>c,k),.5,1))))
for m in(0,.25):R.append(meas(f'VIX5日+25%→×{m}',fm(np.where(vsp(5)>.25,m,1))))
VS=np.where(vsp(5)>.25,.5,1.)
for x,m in((.02,.5),(.03,.5),(.03,.67)):R.append(meas(f'高値{x:.0%}内×{m}＋VIX',fm(np.where(dist<=x,m,1)*VS)))
# 好調時の枠：高値から離れている時だけ使う
d2=dist[pos_];sh0=SHARE
for x in(.02,.03):
    for g in(.25,.5,.75,1.):
        sh=np.where(FULL,1,np.where(GOOD,np.where(d2>x,g,0),1.))
        R.append(meas(f'好調でも高値{x:.0%}超下なら枠{g:.0%}',W0,share=sh));
        for m in(.5,.67):R.append(meas(f'　＋高値{x:.0%}内×{m}（好調{g:.0%}）',fm(np.where(dist<=x,m,1)),share=sh))
D=pd.DataFrame(R).set_index('nm');nv_=D[D.index.str.startswith('素朴')|(D.index=='今')]
for k in('dd5','ulcer','dd'):
    x=nv_[k].abs().to_numpy();o=np.argsort(x);D['x_'+k]=D.cagr-np.interp(D[k].abs(),x[o],nv_.cagr.to_numpy()[o])
x=nv_.odd.abs().to_numpy();o=np.argsort(x);D['x_old']=D.old-np.interp(D.odd.abs(),x[o],nv_.old.to_numpy()[o])
pd.set_option('display.width',300,'display.max_columns',40,'display.max_rows',200);print(D.round(1).to_string());D.to_pickle('dd4.pkl')
b=pd.Series(TC,index=Lx).pct_change().shift(-1)
print('QQQ高値からの距離別 TQQQ翌日の平均年率・ボラ・日数（枠がTQQQを持つ日）')
for lo,h in((-1,.01),(.01,.02),(.02,.03),(.03,.05),(.05,.1),(.1,.2),(.2,1)):
    o=[]
    for a,z in(('2000','2014'),('2015','2026')):
        m=(dist>lo)&(dist<=h)&(W0>0)&(Lx>=a)&(Lx<=str(int(z)+1));v=b[m];o+=[round(v.mean()*252*100),round(v.std()*252**.5*100),int(m.sum())]
    print(lo,h,o)
