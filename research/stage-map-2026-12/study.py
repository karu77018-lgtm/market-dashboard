import pandas as pd,numpy as np
NEW = open('ndx.txt').read().split()  # Nasdaq-100 members, one ticker per word
def st22(W):
    ma=W.rolling(30).mean(); up=ma>=ma.shift(4); ab=W>ma
    s=np.where(ab&up,2,np.where(ab,1,np.where(up,3,4)))
    return pd.DataFrame(s,W.index,W.columns).where(ma.shift(4).notna()&W.notna()),ma
c=pd.read_pickle('c12.pkl').astype(float);v=pd.read_pickle('v12.pkl').astype(float)
c=c[:'2026-12-18'];v=v[:'2026-12-18']; W=c.resample('W-FRI').last(); dv=(c*v).rolling(50,min_periods=40).mean().resample('W-FRI').last()
S,ma=st22(W); liq=(W>=10)&(dv>=2e7)
def run(name,mask):
    out={}
    for h in(4,13,26):
        f=(W.shift(-h)/W-1).where(mask&S.notna()); f=f.clip(upper=f.stack().quantile(.999)) ; rel=f.sub(f.mean(axis=1),axis=0)
        for lab,a,b in(('all','2015','2027'),('15-20','2015','2020'),('21-26','2021','2027')):
            r=[]
            for k in(1,2,3,4):
                x=rel[a:b].where(S[a:b]==k).stack().dropna(); r.append('%+.2f(%d)'%(x.mean()*100,len(x)))
            print(name,h,lab,r)
n=[t for t in NEW if t in W]; m=liq.copy(); run('LIQ',m); m2=pd.DataFrame(False,W.index,W.columns); m2[n]=True; run('NDX',m2)
R=(S!=S.shift()).cumsum(); N=S.copy()
for t in S: N[t]=S[t].groupby(R[t]).cumcount()+1
for k in(1,2,3,4):
    x=N.where((S==k)&liq).stack().dropna(); print(k,'weekly terciles',np.percentile(x,[33.3,66.7]),'ndx',np.percentile(N[n].where(S[n]==k).stack().dropna(),[33.3,66.7]))
f=(W.shift(-13)/W-1).where(liq&S.notna()); rel=f.sub(f.mean(axis=1),axis=0)
cut={1:(1,3),2:(8,23),3:(1,3),4:(4,12)}
for k in cut:
    a,b=cut[k]; print(k,[['%+.2f'%(100*rel[p:q].where((S==k)&(N>lo)&(N<=hi)).stack().dropna().mean()) for p,q in(('2015','2020'),('2021','2027'))] for lo,hi in((0,a),(a,b),(b,999))])
last=S.iloc[-1]; prev=S.iloc[-2]; print(last[n].value_counts().sort_index(), (last[n]!=prev[n]).sum())
