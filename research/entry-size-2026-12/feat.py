import pandas as pd,numpy as np,glob,sys,numba as nb,time
sys.path.insert(0,'/home/claude/karu77018-lgtm/market-dashboard/scripts')
from market_calendar import last_session_of_week
A={}
for f in glob.glob('raw/*.pkl'):A.update(pd.read_pickle(f))
idx=A['QQQ'].index;idx=idx[idx>='2013-01-02'];q=A['QQQ'].reindex(idx);spy=A['SPY'].reindex(idx)
T=sorted(t for t in A if t not in('QQQ','SPY','TQQQ') and len(A[t])>=60);print('tickers',len(T),idx[0],idx[-1],len(idx))
M={k:np.full((len(idx),len(T)),np.nan) for k in('Open','High','Low','Close','Volume')}
for j,t in enumerate(T):
    x=A[t];x=x[~x.index.duplicated()].reindex(idx)
    for k in M:M[k][:,j]=x[k].to_numpy()
O,H,L,C,V=(M[k] for k in('Open','High','Low','Close','Volume'))
H=np.fmax(H,np.fmax(O,C));L=np.fmin(L,np.fmin(O,C))
D=lambda a:pd.DataFrame(a);r=lambda a,n,m=None:D(a).rolling(n,min_periods=m)
F={}
F['m50'],F['m150'],F['m200']=(r(C,n).mean().to_numpy() for n in(50,150,200))
F['hi']=r(H,252,200).max().to_numpy();F['lo']=r(L,252,200).min().to_numpy()
F['dv']=r(C*V,50,40).mean().to_numpy()
dr=H/L-1;F['vc']=(r(dr,10).mean()/r(dr,50).mean()).to_numpy()
F['vd']=(r(V,5).mean()/r(V,50).mean()).to_numpy()
P=np.vstack([np.full((1,C.shape[1]),np.nan),C[:-1]]);F['chg']=np.round(C/P-1,9)
F['prev']=np.vstack([np.full((1,C.shape[1]),np.nan),F['chg'][:-1]])
F['ud']=(r(np.where(C>P,V,0.),50).mean()/r(np.where(C<P,V,0.),50).mean()).to_numpy()
F['el21']=D(L).ewm(span=21,adjust=False).mean().to_numpy()
liq=(C>=10)&(F['dv']>=20e6)
rk=lambda a:D(np.where(liq,a,np.nan)).rank(axis=1,pct=True).to_numpy()*100
R=C/np.vstack([np.full((189,C.shape[1]),np.nan),C[:-189]])-1;F['r189']=R
F['dvp'],F['rsp']=rk(F['dv']),rk(R)
@nb.njit(parallel=False)
def struct(H,L):
    N,K=H.shape;LN=np.full((N,K),np.nan);HL=np.full((N,K),np.nan)
    for j in range(K):
        for n in range(2,11):
            prev=-1;line=np.nan;hl=np.nan;on=False
            for t in range(N):
                if L[t,j]!=L[t,j]:continue
                if on and L[t,j]<hl:on=False
                p=t-n
                if p>=n and L[p,j]==L[p,j]:
                    ok=True
                    for k in range(p-n,t+1):
                        if not(L[k,j]>=L[p,j]):ok=False;break
                    if ok:
                        if prev>=0 and t-prev<260 and L[p,j]>L[prev,j]:
                            m=-1.
                            for k in range(prev,p+1):
                                if H[k,j]>m:m=H[k,j]
                            on=True;line=m;hl=L[p,j]
                        prev=p
                if on and not(LN[t,j]<=line):LN[t,j]=line;HL[t,j]=hl
    return LN,HL
t0=time.time();LN,HL=struct(H,L);print('struct',round(time.time()-t0,1))
ins=C<=LN;F['pos']=np.where(ins&(LN>HL),(C-HL)/(LN-HL),np.nan)
from swing_screener import psar_flags,SAR_PARAMS
wk=np.array(idx.to_period('W-FRI').asi8);fin=np.array([last_session_of_week(d) for d in idx])
S=np.full(C.shape,-9,np.int16);psj=psar_flags
for j in range(C.shape[1]):
    ok=np.where(~np.isnan(C[:,j]))[0]
    if len(ok)<60:continue
    w=wk[ok];st=np.r_[0,np.where(np.diff(w))[0]+1];h=np.maximum.reduceat(H[ok,j],st);l=np.minimum.reduceat(L[ok,j],st);c=C[ok[np.r_[st[1:]-1,len(ok)-1]],j]
    up,fl=psj(h,l,c,*SAR_PARAMS);last=np.where(fl,np.arange(len(fl)),-1);last=np.maximum.accumulate(last)
    k=np.searchsorted(w[st],w);k=np.where(fin[ok],k,k-1)
    a=np.where(up[k],np.where(last[k]>=0,k-last[k],99),-1);S[ok,j]=np.where(k>=9,a,-9)
F['sar']=S.astype(float)
for k in F:F[k]=F[k].astype('float32') if k not in('m50','m150','m200','hi','lo','el21') else F[k]
np.savez('panel.npz',O=O,H=H,L=L,C=C,liq=liq,**F);pd.to_pickle((idx,T,q,spy),'meta.pkl')
