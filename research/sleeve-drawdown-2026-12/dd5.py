import sys;sys.path.insert(0,'/home/claude/market-dashboard/scripts')
from dd2 import *
import warnings;warnings.filterwarnings('ignore')
Q=ff.qc;hi=Q.rolling(252,min_periods=100).max();dist=(1-Q/hi).to_numpy();VX=ff.vix;vsp=lambda n:(VX/VX.shift(n)-1).to_numpy();FM=lambda m:np.where(FULL_,1,m)
def ramp(m,up=.25):
    o=m.copy()
    for i in range(1,len(m)):
        if m[i]>o[i-1]+up:o[i]=o[i-1]+up
    return o
v3,v5=np.where(vsp(3)>.25,.5,1.),np.where(vsp(5)>.30,.5,1.);h3=np.where(dist<=.03,.67,1.);h35=np.where(dist<=.035,.5,1.);v0=np.where(vsp(3)>.25,0,1.)
M={'今':np.ones(len(Lx)),'VIX3日25%':v3,'VIX5日30%':v5,'VIX3日25%→0':v0,'VIX3日25%・戻しは段階':ramp(v3),'高値3%×.67':h3,'高値3.5%×.5':h35,'VIX3＋高値3%×.67':v3*h3,'VIX3＋高値3.5%×.5':v3*h35}
E0={k:acct(W0*FM(m)) for k,m in M.items()};S0=go3(sleeve=False)
ep=[('2015-03-02','2016-03-29'),('2018-01-20','2018-06-13'),('2019-03-21','2019-12-20'),('2020-02-10','2020-06-30'),('2021-08-09','2021-10-28'),('2021-11-19','2023-06-12'),('2023-07-18','2023-11-14'),('2025-02-10','2025-05-12'),('2026-07-01','2026-12-24')]
dd=lambda e:round((e/e.cummax()-1).min()*100,1)
print(pd.DataFrame({k:{a[:7]:dd(e[a:b]) for a,b in ep} for k,e in E0.items()}).T.to_string())
yr_=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(0).astype(int)
print(pd.DataFrame({k:yr_(e) for k,e in E0.items()}).T.to_string())
# どの日が効いたか
for k in('VIX3日25%','VIX5日30%'):
    m=FM(M[k]);d=(np.log(E0[k]).diff()-np.log(E0['今']).diff());act=(m[pos_][idx.searchsorted(E0[k].index[0])-1:-1]<1);t=d.sort_values();print(k,'発動日/年',round((M[k][pos_]<1)[(idx>='2015')].sum()/12,1),'良い上位',[(str(a.date()),round(b*100,1)) for a,b in t[::-1][:6].items()],'悪い上位',[(str(a.date()),round(b*100,1)) for a,b in t[:6].items()],'合計',round(d.sum()*100,1),'上位3除く',round((d.sum()-t[::-1][:3].sum())*100,1))
# 1日遅れ・時間ずらし・ブレイク成功度と枠の設定ずらし
lag1=lambda m:np.r_[1.,m[:-1]];rng=np.random.default_rng(5);
def q(e):t=three(e);return t[0],t[1],dd5(e),t[2],t[4]
print('1日遅れ',{k:np.round(q(acct(W0*lag1(FM(m)))),1).tolist() for k,m in M.items()})
i0=Lx.searchsorted(pd.Timestamp('2015-01-02'))
def shift(m):
    o=m.copy();o[i0:]=np.roll(m[i0:],int(rng.integers(40,len(m)-i0-40)));return o
for k in('VIX3日25%','VIX5日30%','高値3%×.67','高値3.5%×.5','VIX3＋高値3%×.67'):
    P=np.array([q(acct(W0*FM(shift(M[k])))) for _ in range(120)]);a=q(E0[k]);print(k,'ずらし対照 年率',np.percentile(P[:,0],[5,50,95]).round(1),'実際',round(a[0],1),round((P[:,0]<a[0]).mean()*100),'% | 最大DD',np.percentile(P[:,1],[5,50,95]).round(1),round(a[1],1),round((P[:,1]<a[1]).mean()*100),'% | DD5',np.percentile(P[:,2],[5,50,95]).round(1),round(a[2],1),round((P[:,2]<a[2]).mean()*100),'%')
hs=sig(ud=99,low=-1);sm=np.zeros(N);ct=np.zeros(N)
def share(win,hz,rec,mn):
    sm=np.zeros(N);ct=np.zeros(N)
    for i,j in zip(*np.where(hs)):
        if i+hz<N and C[i+hz,j]==C[i+hz,j]:sm[i]+=C[i+hz,j]/C[i,j]-1;ct[i]+=1
    a,b=np.cumsum(sm),np.cumsum(ct);g=True;o=np.ones(N,bool)
    for i in range(win+hz,N):
        n=b[i-hz]-b[i-hz-win]
        if n>=mn:
            v=(a[i-hz]-a[i-hz-win])/n
            if g and v<0:g=False
            elif not g and v>rec:g=True
        o[i]=g
    return np.where(FULL,1.,np.where(o,0.,1.))
SH=[share(int(63*rng.uniform(.75,1.25)),int(round(10*rng.uniform(.75,1.25))),.015*rng.uniform(.75,1.25),int(rng.integers(4,7))) for _ in range(40)]
WW=[W0,FF['center'].fillna(0).to_numpy(float),FF['avg'].fillna(0).to_numpy(float)]
J={k:np.array([q(acct(WW[n%3]*FM(m),share=x)) for n,x in enumerate(SH)]) for k,m in M.items()}
Jc=np.array([q(acct(WW[n%3]*.9,share=x)) for n,x in enumerate(SH)]);J['素朴×0.9']=Jc
for k,x in J.items():d=x-J['今'];print('設定ずらし40通り',k.ljust(16),'中央値 年率/DD/DD5',np.median(x[:,:3],0).round(1),'今より年率上',round((d[:,0]>0).mean()*100),'DD浅い',round((d[:,1]>0).mean()*100),'DD5浅い',round((d[:,2]>0).mean()*100),'年率差の中央',round(np.median(d[:,0]),1),'DD差',round(np.median(d[:,1]),1),'DD−30%以内',round((x[:,1]>-30).mean()*100))
