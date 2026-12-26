from eng3 import *
import pickle
ff,FF=pickle.load(open('sub/F.pkl','rb'));Lx=ff.index;W0=FF['ens'].fillna(0).to_numpy(float);TO,TC=ff.to.to_numpy(float),ff.tc.to_numpy(float);FULL_=FF.full.fillna(False).to_numpy(bool)
def nav(w,cost=.0005):
    n=len(w);a=np.ones(n);b=np.ones(n);u=0.;c=1.;w=np.nan_to_num(np.asarray(w,float))
    for i in range(1,n):
        no=u*TO[i]+c;t=w[i-1]*no;no-=abs(t-u*TO[i])*cost;u=w[i-1]*no/TO[i];c=no*(1-w[i-1]);a[i]=no;b[i]=u*TC[i]+c
    return a,b
pos_=Lx.get_indexer(idx)
def dd5(e):
    x=e.to_numpy();r=[];pk=np.maximum.accumulate(x);d=x/pk-1;y=d.copy()
    for _ in range(5):
        t=int(y.argmin());
        if y[t]>=0:break
        r.append(y[t]);p=int(x[:t+1].argmax()) if y[t]==d[t] else t
        z=t
        while z<len(x) and x[z]<pk[t]:z+=1
        s_=t
        while s_>0 and pk[s_-1]==pk[t]:s_-=1
        y[s_:z]=0
    return np.mean(r)*100
def acct(w,share=None,mask=None,start='2015-01-02',**k):
    import eng3
    a,b=nav(w);s=(eng3.FO,eng3.FC,eng3.SHARE);eng3.FO,eng3.FC=a[pos_],b[pos_]
    if share is not None:eng3.SHARE=share
    try:return go3(mask=mask,start=start,**k)
    finally:eng3.FO,eng3.FC,eng3.SHARE=s
A00,B00=Lx.searchsorted(pd.Timestamp('2000-03-24')),Lx.searchsorted(pd.Timestamp('2014-12-31'))
def meas(nm,w,share=None,**k):
    e=acct(w,share,**k);t=three(e);b=pd.Series(nav(w)[1],index=Lx);o=st(b[A00:B00]);return dict(nm=nm,cagr=t[0],dd=t[1],dd5=dd5(e),ulcer=float(np.sqrt(((e/e.cummax()-1)**2).mean())*100),h1=t[2],d1=t[3],h2=t[4],d2=t[5],old=o[0],odd=o[1],y26=(e.iloc[-1]/e[:'2025'].iloc[-1]-1)*100)
