from eng import *
import warnings;warnings.filterwarnings('ignore')
dfm=lambda a:pd.DataFrame(a)
E50=dfm(C).rolling(50).mean().to_numpy();E10L=dfm(L).ewm(span=10,adjust=False).mean().to_numpy();E34L=dfm(L).ewm(span=34,adjust=False).mean().to_numpy();E50L=dfm(L).ewm(span=50,adjust=False).mean().to_numpy()
ADR=(dfm(np.where(L>0,H/L-1,np.nan)).rolling(20).mean()).to_numpy()
BY=ord_by(sig())
def go2(by=None,mask=None,reg=None,share=None,fo=None,fc=None,start='2015-01-02',end='2026-12-24',size=1/6,slots=6,stock_cap=.8,name_cap=.4,trail=.15,stop=.08,adds=(.10,.20),addk=1.,cost=.001,log=None,
        slow=None,slow_at=None,trail2=None,stopadr=None,by2=None,win_at=.2,win_days=60,swap=None,sigadd=False,voltgt=None,conf=1,add_reserve=False,timestop=None,sigfirst=False,sizef=None):
    reg=REG if reg is None else reg;share=np.zeros(N) if share is None else share;fo=ONE if fo is None else fo;fc=ONE if fc is None else fc;by=BY if by is None else by
    i0=idx.searchsorted(pd.Timestamp(start));i1=idx.searchsorted(pd.Timestamp(end),side='right');cash,fu,pos=1.,0.,{};px=set();pb=[];pa=[];ps=0.;eq=np.empty(i1-i0);wins={};inv=0.
    OK=(lambda j:True) if mask is None else (lambda j:mask[j])
    def out(j,i,x):
        nonlocal cash
        p=pos.pop(j);v=p['sh']*x*(1-cost);cash+=v
        if p['hi']/p['entry']-1>=win_at:wins[j]=i
        if log is not None:log.append((p['d'],j,i,v-p['inv'],p['eq'],x/p['entry']-1))
    for i in range(i0,i1):
        op=lambda j:(O[i,j] if O[i,j]==O[i,j] else pos[j]['last'])
        for j in px:
            if j in pos:out(j,i,op(j))
        px=set();stocks=sum(p['sh']*op(j) for j,p in pos.items());E=cash+fu*fo[i]+stocks
        def spend(a):
            nonlocal cash,fu
            t=min(cash,a);cash-=t;fu-=(a-t)/fo[i]
        def do_add():
            nonlocal stocks
            for j,a0 in pa:
                if j not in pos or O[i,j]!=O[i,j]:continue
                p=pos[j];a=min(a0,max(0.,min(name_cap*E-p['sh']*O[i,j],stock_cap*E-stocks)),cash+fu*fo[i])
                if a>0:spend(a);p['sh']+=a*(1-cost)/O[i,j];p['inv']+=a;stocks+=a
        def do_buy():
            nonlocal stocks
            for j in pb:
                if j in pos or not O[i,j]>0:continue
                u=E*(size if sizef is None else sizef(i-1,j))
                if voltgt:u=E*min(.25,max(.08,voltgt/ADR[i-1,j]*size))
                if swap is not None and (len(pos)>=slots or min(cash+fu*fo[i],stock_cap*E-stocks)<=u*.25):
                    c=[(op(k)/pos[k]['entry']-1,k) for k in pos if i-pos[k]['d']>=5 and O[i,k]==O[i,k]]
                    c=[z for z in c if z[0]<swap]
                    if c:
                        k=min(c)[1];stocks-=pos[k]['sh']*op(k);out(k,i,op(k))
                if len(pos)>=slots:break
                a=min(u,cash+fu*fo[i],max(0.,stock_cap*E-stocks))
                if a<=u*.25:continue
                spend(a);o=O[i,j];stocks+=a;sp=stop if stopadr is None else min(.12,max(.05,stopadr*ADR[i-1,j]))
                pos[j]=dict(d=i,entry=o,stop=o*(1-sp),sh=a*(1-cost)/o,inv=a,unit=u,trig=set(),last=o,hi=o,eq=E,below=0)
        if sigfirst:do_buy();do_add()
        else:do_add();do_buy()
        pa=[];pb=[];idle=cash+fu*fo[i];fu=idle*ps/fo[i];cash=idle-fu*fo[i]
        for j in list(pos):
            p=pos[j];o,l,c=O[i,j],L[i,j],C[i,j]
            if c!=c:continue
            if l<=p['stop']:out(j,i,min(o,p['stop']));continue
            p['last']=c;p['hi']=max(p['hi'],c);pk=p['hi']/p['entry']-1
            big=slow_at is not None and pk>=slow_at
            ln=(slow if big else EL)[i,j];tr=trail2 if (big and trail2) else trail
            p['below']=p['below']+1 if c<ln else 0
            if p['below']>=conf or c<=p['hi']*(1-tr) or (timestop and i-p['d']>=timestop[0] and c/p['entry']-1<timestop[1]):px.add(j);continue
            for k,lv in enumerate(adds):
                if k not in p['trig'] and round(c/p['entry']-1,9)>=lv:p['trig'].add(k);pa.append((j,p['unit']*addk))
        if reg[i]:
            t=[j for j in by.get(i,[]) if OK(j)]
            if sigadd:
                for j in t:
                    if j in pos and j not in px and C[i,j]>pos[j]['entry']*1.05:pa.append((j,pos[j]['unit']))
            if by2 is not None:t+=[j for j in by2.get(i,[]) if j not in t and OK(j) and i-wins.get(j,-999)<=win_days]
            pb=[j for j in t if j not in pos or j in px]
        ps=float(share[i]);sv=sum(p['sh']*p['last'] for p in pos.values());eq[i-i0]=cash+fu*fc[i]+sv;inv+=sv/eq[i-i0]
    go2.w=inv/(i1-i0);return pd.Series(eq,index=idx[i0:i1])
rng=np.random.default_rng(7);SUB=[rng.random(K)<.8 for _ in range(60)]
SL=dict(share=SHARE,fo=FO,fc=FC)
def row(nm,base,**k):
    lg=[];e=go2(log=lg,**k);w=go2.w;a=three(e);f=three(go2(**k,**SL));y=e.groupby(e.index.year).last();y26=(y[2026]/y[2025]-1)*100
    d=np.array([three(go2(mask=m,**k)) for m in SUB]);D=d-base[0];s2=np.array([three(go2(mask=m,**k,**SL)) for m in SUB])-base[1]
    return dict(nm=nm,tr=len(lg)/12,w=w*100,cagr=a[0],dd=a[1],h1=a[2],h2=a[4],mar=a[0]/-a[1],y26=y26,tot=f[0],tdd=f[1],t1=f[2],t2=f[4],d=np.median(D[:,0]),ddd=np.median(D[:,1]),p=(D[:,0]>0).mean()*100,p1=(D[:,2]>0).mean()*100,p2=(D[:,4]>0).mean()*100,dt=np.median(s2[:,0]),pt=(s2[:,0]>0).mean()*100,pt1=(s2[:,2]>0).mean()*100,pt2=(s2[:,4]>0).mean()*100)
def base():return np.array([three(go2(mask=m)) for m in SUB]),np.array([three(go2(mask=m,**SL)) for m in SUB])
def show(R):
    D=pd.DataFrame(R).set_index('nm');pd.set_option('display.width',300,'display.max_columns',40,'display.max_rows',200);print(D.round(1).assign(mar=D.mar.round(2)).to_string());return D
