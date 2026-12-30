import pickle,numpy as np,pandas as pd,numba as nb
D=pickle.load(open('d.pkl','rb'));idx=D['idx'];N=len(idx);K=len(D['nm']);O,H,L,C,EL,VC,R=(np.ascontiguousarray(np.asarray(D[k],float)) for k in('O','H','L','C','EL','VC','R'))
TO,TC,near,W,Wc=(np.asarray(D[k],float) for k in('TO','TC','near','W','Wc'));FULL,GOOD,REG=D['FULL'],D['GOOD'],np.asarray(D['REG'],bool)
@nb.njit
def fee(a,E,mode,U):
    if mode==0:return 0.
    if mode==1:return a*.001
    return min(a*.00495,22.*E/U)
@nb.njit
def sim(O,L,C,EL,VC,R,S,REG,TO,TC,SH,WT,SZ,i0,i1,mode,U,slip,stop,trail,ex,a1,a2,vcmax,slots,cap,drift,conf,force):
    K=O.shape[1];cash=1.;tq=0.;sh=np.zeros(K);en=np.zeros(K);hi=np.zeros(K);un=np.zeros(K);la=np.zeros(K);tr=np.zeros(K);inv=np.zeros(K);bel=np.zeros(K);px=np.zeros(K,nb.boolean);ad=np.zeros(K);buy=np.zeros(K);nx=0
    eq=np.ones(i1-i0);fees=0.;nord=0;last=-1.;ntr=0;w=0.;l=0.;nw=0;nq=0
    s2=slip/2;m2=mode
    for i in range(i0,i1):
        E=eq[i-i0-1] if i>i0 else 1.
        def_=0
        if i>i0:
            # sells
            for k in range(K):
                if sh[k]>0 and O[i,k]==O[i,k] and (px[k] or O[i,k]<=en[k]*(1-stop)):
                    a=sh[k]*O[i,k]*(1-slip);c=fee(a,E,mode,U);cash+=a-c;fees+=c/E;nord+=1;pl=(a-c-inv[k])/E;ntr+=1
                    if pl>0:w+=pl;nw+=1
                    else:l-=pl
                    sh[k]=0.
            st=0.;n=0
            for k in range(K):
                px[k]=False
                if sh[k]>0:
                    st+=sh[k]*(O[i,k] if O[i,k]==O[i,k] else la[k]);n+=1
            Eo=cash+tq*TO[i]+st
            # needs
            for ph in range(2):
                while True:
                    b=-1;br=-1e18
                    for k in range(K):
                        if ph==0 and ad[k]>0 and sh[k]>0 and O[i,k]==O[i,k]:b=k;break
                        if ph==1 and buy[k]>0 and sh[k]<=0 and O[i,k]>0:
                            r=R[i-1,k]
                            if r>br:br=r;b=k
                    if b<0:break
                    k=b
                    if ph==0:a=min(un[k]*ad[k],cap*Eo-sh[k]*O[i,k]);ad[k]=0.
                    else:
                        a=Eo*buy[k];buy[k]=0.
                        if n>=slots:continue
                    a=min(a,cash+tq*TO[i])
                    if a<=.01*Eo:continue
                    if a>cash:
                        g=min(tq*TO[i],(a-cash)*1.006);tq-=g/TO[i];g*=1-s2;c=fee(g,E,mode,U)*(0.5 if mode==1 else 1.);cash+=g-c;fees+=c/E;nord+=1;nq+=1
                    a=min(a,cash);c=fee(a,E,mode,U);x=(a-c)/(O[i,k]*(1+slip));cash-=a;fees+=c/E;nord+=1
                    if ph==1:
                        en[k]=O[i,k];hi[k]=O[i,k];la[k]=O[i,k];un[k]=a;tr[k]=0;inv[k]=0;n+=1;bel[k]=0
                    sh[k]+=x;inv[k]+=a
            for k in range(K):ad[k]=0.;buy[k]=0.
            key=SH[i-1]*WT[i-1];idle=cash+tq*TO[i];h=tq*TO[i];g=key*idle
            if ((key!=last and (force or key==0. or key==1.)) or abs(g-h)>drift*Eo) and abs(g-h)>.001*Eo:
                if g<h:
                    a=h-g;tq-=a/TO[i];a*=1-s2;c=fee(a,E,mode,U)*(0.5 if mode==1 else 1.);cash+=a-c
                else:
                    a=min(g-h,cash);c=fee(a,E,mode,U)*(0.5 if mode==1 else 1.);tq+=(a-c)/(TO[i]*(1+s2));cash-=a
                fees+=c/E;nord+=1;nq+=1
            last=key
            for k in range(K):
                if sh[k]<=0 or C[i,k]!=C[i,k]:continue
                if L[i,k]<=en[k]*(1-stop):
                    a=sh[k]*en[k]*(1-stop)*(1-slip);c=fee(a,E,mode,U);cash+=a-c;fees+=c/E;nord+=1;pl=(a-c-inv[k])/E;ntr+=1
                    if pl>0:w+=pl;nw+=1
                    else:l-=pl
                    sh[k]=0.;continue
                la[k]=C[i,k];hi[k]=max(hi[k],C[i,k]);bel[k]=bel[k]+1 if C[i,k]<EL[i,k] else 0
                if (ex and bel[k]>=conf) or C[i,k]<hi[k]*(1-trail):px[k]=True;continue
                u=C[i,k]/en[k]-1+1e-9
                for z in range(2):
                    lv=a1 if z==0 else a2;bit=1 if z==0 else 2
                    if u>=lv and (int(tr[k])&bit)==0:
                        tr[k]+=bit
                        if VC[i,k]<=vcmax:ad[k]+=1
        if REG[i]:
            for k in range(K):
                if S[i,k] and (sh[k]<=0 or px[k]):buy[k]=SZ[i]
        v=cash+tq*TC[i]
        for k in range(K):
            if sh[k]>0:v+=sh[k]*la[k]
        eq[i-i0]=v
    y=(i1-i0)/252
    return eq,fees/y,nord/y,ntr/y,nw/max(1,ntr),w/max(l,1e-9),nq/y
SH0=np.where(FULL,1.,np.where(GOOD,0.,np.where(near>=-.03,.75,1.)));SZ0=np.where(near>=-.02,1/12,.2);S0=D['V']['base'];GATE=D['nx']>7
def go(S=None,gate=True,SH=None,WT=None,SZ=None,reg=None,mode=2,U=33333.,slip=.001,stop=.08,trail=.15,ex=True,a1=.1,a2=.2,vcmax=.9,slots=6,cap=.4,drift=.1,conf=1,force=True,mask=None,a='2015-01-02',b='2026-12-29',OO=None):
    s=(S0 if S is None else S)
    if gate:s=s&GATE
    if mask is not None:s=s&mask
    i0=idx.searchsorted(pd.Timestamp(a));i1=idx.searchsorted(pd.Timestamp(b),side='right')
    r=sim(O,L,C,EL,VC,R,s,REG if reg is None else reg,TO,TC,SH0 if SH is None else SH,W if WT is None else WT,SZ0 if SZ is None else SZ,i0,i1,mode,U,slip,stop,trail,ex,a1,a2,vcmax,slots,cap,drift,conf,force)
    return pd.Series(r[0],index=idx[i0:i1]),r[1:]
def cg(e):return (e.iloc[-1]/e.iloc[0])**(365.25/(e.index[-1]-e.index[0]).days)-1
def st(e):return cg(e)*100,(e/e.cummax()-1).min()*100,cg(e[:'2020-12-31'])*100,cg(e['2020-12-31':])*100
