from eng2 import *
q=pd.Series(QC);hh=q.rolling(252).max().to_numpy();s=sig();gap=np.vstack([O[1:]/C[:-1]-1,np.full((1,K),np.nan)])
hz=lambda x:REG&~(QC>=hh*(1-x))
V={'20/8':dict(size=.2),'16.7/5':dict(stop=.05),'16.7/4':dict(stop=.04),'20/5':dict(size=.2,stop=.05),'20/4':dict(size=.2,stop=.04),'上限100':dict(stock_cap=1.),'1銘柄50%':dict(name_cap=.5),'+7,15':dict(adds=(.07,.15)),'高値0.5%':dict(reg=hz(.005)),'高値1%':dict(reg=hz(.01)),'高値1.5%':dict(reg=hz(.015)),'高値2%':dict(reg=hz(.02)),'高値3%':dict(reg=hz(.03)),'出来高1.1':dict(by=ord_by(sig(vd=1.1))),'20/8+高値1%':dict(size=.2,reg=hz(.01)),'20/8+高値2%':dict(size=.2,reg=hz(.02))}
lg=[];
for k in ({},V['20/5'],V['高値2%'],V['出来高1.1']):go2(log=lg,**k)
c=pd.Series(1,index=[x[1] for x in lg]);pl=pd.DataFrame([(x[1],x[3]/x[4]) for x in lg]).groupby(0)[1].sum().sort_values(ascending=False);top=list(pl.index[:25])
bs={j:None for j in top}
for j in top:
    m=np.ones(K,bool);m[j]=False;bs[j]=(three(go2(mask=m)),three(go2(mask=m,**SL)))
b0,b1=three(go2()),three(go2(**SL))
m5=np.ones(K,bool);m5[top[:5]]=False;b5=three(go2(mask=m5));print('抜く5銘柄',[T[j] for j in top[:5]],np.round(b5,1))
for n,k in V.items():
    a,f=three(go2(**k)),three(go2(**k,**SL));d=[];D=[];t=[]
    for j in top:
        m=np.ones(K,bool);m[j]=False;x=three(go2(mask=m,**k));d.append((x[0]-bs[j][0][0],x[2]-bs[j][0][2],x[4]-bs[j][0][4],x[1]-bs[j][0][1]));t.append(three(go2(mask=m,**k,**SL))[0]-bs[j][1][0])
    d=np.array(d);w=d.argmin(0);x5=three(go2(mask=m5,**k))
    print(n.ljust(10),'差 全',round(a[0]-b0[0],1),'前',round(a[2]-b0[2],1),'後',round(a[4]-b0[4],1),'DD',round(a[1]-b0[1],1),'| 1銘柄抜き最悪 全',round(d[:,0].min(),1),T[top[w[0]]],'前',round(d[:,1].min(),1),'後',round(d[:,2].min(),1),T[top[w[2]]],'DD最悪',round(d[:,3].min(),1),'| 総合 差',round(f[0]-b1[0],1),'最悪',round(min(t),1),'| 上位5抜き',np.round(np.array(x5)-np.array(b5),1)[[0,1,2,4]])
# 高値圏の近くで買った分と、それ以外
b=s&REG[:,None];b[:idx.searchsorted(pd.Timestamp('2015-01-02'))]=False
for a_,z in((0,.005),(.005,.01),(.01,.02),(.02,.03),(.03,.05),(.05,.08),(.08,.3)):
    dd=1-QC/hh;g=((dd>=a_)&(dd<z))[:,None];p=ps(persig(b&g));print('QQQ高値から',a_,z,{k:round(float(v),1) for k,v in p.items()})
print('今のQQQ 高値から',round((QC[-1]/hh[-1]-1)*100,1))
