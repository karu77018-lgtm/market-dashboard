from eng2 import *
near=1-QC/pd.Series(QC).rolling(252).max().to_numpy();CORE=np.where(near<=.02,1/12,.2)
def go3(core=None,ext=None,mask=None,sleeve=True,xs=1/12,xn=3,xcap=.3,xgate=None,shared=False,xadd=True,start='2015-01-02',cost=.001,stock_cap=.8,slots=6,log=None,trail=.15,stop=.08):
    core=BY if core is None else core;ext=ext or {};share=SHARE if sleeve else np.zeros(N);fo,fc=(FO,FC) if sleeve else (ONE,ONE)
    i0=idx.searchsorted(pd.Timestamp(start));i1=N;cash,fu,pos=1.,0.,{};px=set();pb=[];pa=[];ps=0.;eq=np.empty(i1-i0)
    ok=(lambda j:True) if mask is None else (lambda j:mask[j])
    def out(j,i,x):
        nonlocal cash
        p=pos.pop(j);v=p['sh']*x*(1-cost);cash+=v
        if log is not None:log.append((p['d'],j,i,v-p['inv'],p['eq'],x/p['entry']-1,p['x']))
    for i in range(i0,i1):
        op=lambda j:(O[i,j] if O[i,j]==O[i,j] else pos[j]['last'])
        for j in px:
            if j in pos:out(j,i,op(j))
        px=set();val=lambda t=None:sum(p['sh']*op(j) for j,p in pos.items() if t is None or p['x']==t);st_=val();E=cash+fu*fo[i]+st_
        def spend(a):
            nonlocal cash,fu
            t=min(cash,a);cash-=t;fu-=(a-t)/fo[i]
        for j,a0 in pa:
            if j not in pos or O[i,j]!=O[i,j]:continue
            p=pos[j];room=min(.4*E-p['sh']*O[i,j],stock_cap*E-val())
            if p['x']:room=min(room,xcap*E-val(1))
            a=min(a0,max(0.,room),cash+fu*fo[i])
            if a>0:spend(a);p['sh']+=a*(1-cost)/O[i,j];p['inv']+=a
        pa=[]
        for j,x in pb:
            if j in pos or not O[i,j]>0:continue
            nx=sum(p['x'] for p in pos.values());nc=len(pos)-nx
            if shared:
                if len(pos)>=slots:continue
            elif (x and nx>=xn) or (not x and nc>=slots):continue
            u=E*(xs if x else CORE[i-1]);room=stock_cap*E-val()
            if x:room=min(room,xcap*E-val(1))
            a=min(u,cash+fu*fo[i],max(0.,room))
            if a<=u*.25:continue
            spend(a);o=O[i,j];pos[j]=dict(d=i,entry=o,stop=o*(1-stop),sh=a*(1-cost)/o,inv=a,unit=u,trig=set(),last=o,hi=o,eq=E,x=x)
        pb=[];idle=cash+fu*fo[i];fu=idle*ps/fo[i];cash=idle-fu*fo[i]
        for j in list(pos):
            p=pos[j];o,l,c=O[i,j],L[i,j],C[i,j]
            if c!=c:continue
            if l<=p['stop']:out(j,i,min(o,p['stop']));continue
            p['last']=c;p['hi']=max(p['hi'],c)
            if c<EL[i,j] or c<=p['hi']*(1-trail):px.add(j);continue
            if p['x'] and not xadd:continue
            for k,lv in enumerate((.1,.2)):
                if k not in p['trig'] and round(c/p['entry']-1,9)>=lv:p['trig'].add(k);pa.append((j,p['unit']))
        if REG[i]:
            c0=[j for j in core.get(i,[]) if ok(j)];pb=[(j,0) for j in c0 if j not in pos or j in px]
            if xgate is None or xgate[i]:pb+=[(j,1) for j in ext.get(i,[]) if ok(j) and j not in c0 and (j not in pos or j in px)]
        ps=float(share[i]);eq[i-i0]=cash+fu*fc[i]+sum(p['sh']*p['last'] for p in pos.values())
    return pd.Series(eq,index=idx[i0:i1])
liq=Z['liq'].astype(bool);nb=None
for k,m in parts(dv=0).items():
    if k!='dv':nb=m if nb is None else nb&m
nb=nb.copy();nb[:np.searchsorted(idx,pd.Timestamp('2014-06-01'))]=False
RKD=dfm(np.where(liq,-Z['dv'],np.nan).astype('float32')).rank(axis=1).to_numpy('float32');COREM=sig()
ext_=lambda lo,hi:ord_by(nb&~COREM&(RKD<=hi)&(RKD>lo))
def row3(nm,B,**k):
    lg=[];a=three(go3(sleeve=False,log=lg,**k));f=three(go3(**k));x=[z for z in lg if z[6]];r=np.array([z[5] for z in x])*100
    d=np.array([three(go3(mask=m,sleeve=False,**k)) for m in SUB])-B[0];t=np.array([three(go3(mask=m,**k)) for m in SUB])-B[1]
    return dict(nm=nm,tr=len(lg)/12,xtr=len(x)/12,xm=r.mean() if len(r) else np.nan,cagr=a[0],dd=a[1],h1=a[2],h2=a[4],tot=f[0],tdd=f[1],t1=f[2],t2=f[4],p=(d[:,0]>0).mean()*100,p1=(d[:,2]>0).mean()*100,p2=(d[:,4]>0).mean()*100,dt=np.median(t[:,0]),pt=(t[:,0]>0).mean()*100,pt1=(t[:,2]>0).mean()*100,pt2=(t[:,4]>0).mean()*100)
