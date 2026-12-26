from lib import *
import numba as nb
EL=Z['el21'];COL={t:j for j,t in enumerate(T)}
def health():
    s=sig(ud=99,low=-1);sm=np.zeros(N);ct=np.zeros(N)
    for i,j in zip(*np.where(s)):
        if i+10<N and C[i+10,j]==C[i+10,j]:sm[i]+=C[i+10,j]/C[i,j]-1;ct[i]+=1
    a,b=np.cumsum(sm),np.cumsum(ct);good=True;out=np.ones(N,bool)
    for i in range(73,N):
        k=b[i-10]-b[i-73]
        if k>=5:
            v=(a[i-10]-a[i-73])/k
            if good and v<0:good=False
            elif not good and v>.015:good=True
        out[i]=good
    return out
GOOD=health()
_f=pd.read_pickle('/home/claude/bt/sub/tqfund.pkl')['proxy'].reindex(idx).ffill();FO,FC,FULL=_f.nav_o.to_numpy(float),_f.nav_c.to_numpy(float),_f.full.fillna(False).to_numpy(bool)
SHARE=np.where(FULL,1.,np.where(GOOD,0.,1.));ONE=np.ones(N)
@nb.njit
def trades(I,J,O,H,L,C,EL,cost,stop,trail):
    """各シグナルを単独で売買（翌寄り、買い増しなし）。戻り値：損益率、手仕舞い日"""
    n=len(I);R=np.full(n,np.nan);X=np.full(n,-1);N=C.shape[0]
    for a in range(n):
        i,j=I[a],J[a]
        if i+1>=N or not(O[i+1,j]>0):continue
        e=O[i+1,j]*(1+cost);st=O[i+1,j]*(1-stop);hi=O[i+1,j];last=e;px=False
        for k in range(i+1,N):
            o,l,c=O[k,j],L[k,j],C[k,j]
            if c!=c:
                if k==N-1:R[a]=last*(1-cost)/e-1;X[a]=k
                continue
            if px:R[a]=o*(1-cost)/e-1;X[a]=k;break
            if l<=st:R[a]=min(o,st)*(1-cost)/e-1;X[a]=k;break
            last=c;hi=max(hi,c)
            if c<EL[k,j] or c<=hi*(1-trail):px=True
            if k==N-1:R[a]=c*(1-cost)/e-1;X[a]=k
    return R,X
def persig(s,cost=.001,stop=.08,trail=.15):
    """同じ銘柄は手仕舞うまで再エントリーしない"""
    I,J=np.where(s);R,X=trades(I,J,O,H,L,C,EL,cost,stop,trail);keep=[];busy={}
    for a in range(len(I)):
        if R[a]!=R[a] or busy.get(J[a],-1)>I[a]:continue
        busy[J[a]]=X[a];keep.append(a)
    k=np.array(keep,int);return pd.DataFrame(dict(i=I[k],j=J[k],r=R[k]*100,x=X[k],y=yr[I[k]]))
def ord_by(s,key=None):
    key=Z['rsp'] if key is None else key;out={}
    for i in np.where(s.any(1))[0]:
        j=np.where(s[i])[0];out[i]=j[np.argsort(-key[i,j],kind='stable')].tolist()
    return out
def go(s,reg=None,share=None,fo=None,fc=None,start='2015-01-02',end='2026-12-24',size=1/6,slots=6,stock_cap=.8,name_cap=.4,trail=.15,stop=.08,adds=(.10,.20),cost=.001,log=None,key=None):
    reg=REG if reg is None else reg;share=np.zeros(N) if share is None else share;fo=ONE if fo is None else fo;fc=ONE if fc is None else fc
    by=ord_by(s,key);i0=idx.searchsorted(pd.Timestamp(start));i1=idx.searchsorted(pd.Timestamp(end),side='right')
    cash,fu,pos=1.,0.,{};px=set();pb=[];pa=[];ps=0.;eq=np.empty(i1-i0);inv=0.
    for i in range(i0,i1):
        op=lambda j:(O[i,j] if O[i,j]==O[i,j] else pos[j]['last'])
        for j in px:
            if j in pos:
                p=pos.pop(j);v=p['sh']*(O[i,j] if O[i,j]==O[i,j] else p['last']);cash+=v*(1-cost)
                if log is not None:log.append((p['d'],j,i,v*(1-cost)-p['inv'],p['eq'],v/p['sh']/p['entry']-1))
        px=set();stocks=sum(p['sh']*op(j) for j,p in pos.items());E=cash+fu*fo[i]+stocks
        def spend(a):
            nonlocal cash,fu
            t=min(cash,a);cash-=t;fu-=(a-t)/fo[i]
        for j,a0 in pa:
            if j not in pos or O[i,j]!=O[i,j]:continue
            p=pos[j];a=min(a0,max(0.,min(name_cap*E-p['sh']*O[i,j],stock_cap*E-stocks)),cash+fu*fo[i])
            if a>0:spend(a);p['sh']+=a*(1-cost)/O[i,j];p['inv']+=a;stocks+=a
        pa=[]
        for j in pb:
            if j in pos or not O[i,j]>0:continue
            if len(pos)>=slots:break
            u=E*size;a=min(u,cash+fu*fo[i],max(0.,stock_cap*E-stocks))
            if a<=u*.25:continue
            spend(a);o=O[i,j];stocks+=a;pos[j]=dict(d=i,entry=o,stop=o*(1-stop),sh=a*(1-cost)/o,inv=a,unit=u,trig=set(),last=o,hi=o,eq=E)
        pb=[];idle=cash+fu*fo[i];fu=idle*ps/fo[i];cash=idle-fu*fo[i]
        for j in list(pos):
            p=pos[j];o,l,c=O[i,j],L[i,j],C[i,j]
            if c!=c:continue
            if l<=p['stop']:
                x=min(o,p['stop']);v=p['sh']*x*(1-cost);cash+=v
                if log is not None:log.append((p['d'],j,i,v-p['inv'],p['eq'],x/p['entry']-1))
                del pos[j];continue
            p['last']=c;p['hi']=max(p['hi'],c)
            if c<EL[i,j] or c<=p['hi']*(1-trail):px.add(j);continue
            for k,lv in enumerate(adds):
                if k not in p['trig'] and round(c/p['entry']-1,9)>=lv:p['trig'].add(k);pa.append((j,p['unit']))
        if reg[i] and i in by:pb=[j for j in by[i] if j not in pos or j in px]
        ps=float(share[i]);sv=sum(p['sh']*p['last'] for p in pos.values());eq[i-i0]=cash+fu*fc[i]+sv;inv+=sv/eq[i-i0]
    go.w=inv/(i1-i0);return pd.Series(eq,index=idx[i0:i1])
def st(e,a=None,b=None):
    e=e[a:b];y=(e.index[-1]-e.index[0]).days/365.25;return ((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100,(e/e.cummax()-1).min()*100
def three(e):return [*st(e),*st(e,None,'2020'),*st(e,'2020-12-31')]
def ps(t):
    if not len(t):return dict(n=0)
    r=t.r.to_numpy();w=r[r>0].sum();l=-r[r<=0].sum();q=np.sort(r)[::-1]
    return dict(n=len(r),mean=r.mean(),win=(r>0).mean()*100,PF=w/l if l else np.inf,exT=q[max(1,len(q)//50):].mean(),m1=r[t.y<=2020].mean(),m2=r[t.y>2020].mean())
