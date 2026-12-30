import sys,json,warnings,glob,os,pickle,time;warnings.filterwarnings('ignore');sys.path.insert(0,'/home/claude/mdr/scripts')
from lib import *
import tqqq_rule as tr,yfinance as yf
from concurrent.futures import ThreadPoolExecutor
A={}
for f in glob.glob('raw/*.pkl'):A.update(pd.read_pickle(f))
b=json.load(open(glob.glob('/tmp/claude-tool-results/*/toolu_01GBNff*')[0]))['bars']
hy=pd.Series(b['c'],index=pd.to_datetime(b['t'],unit='s').normalize())
q,t,v=A['QQQ'].reindex(idx),A['TQQQ'].reindex(idx),A['^VIX']
f=pd.DataFrame(dict(qo=q.Open,qh=q.High,ql=q.Low,qc=q.Close,qv=q.Volume,to=t.Open,tc=t.Close,vix=v.Close.reindex(idx).ffill(),vixh=v.High.reindex(idx).ffill()));f['hy']=tr.known_before(hy,idx);f['gold']=np.nan
avg,W,_=tr.ensemble_frame(f);cen,_=tr.compute_frame(f)
print('HY',hy.index[0],len(hy),'W nan',np.isnan(W).sum(),'W2015-',np.mean(W[500:]))
V={'base':sig(),'health':sig(ud=99,low=-1),'ud':sig(ud=99),'low':sig(low=-1),'sar':sig(sar=False),'vc':sig(vc=9),'vc1':sig(vc=1.),'vd':sig(vd=9),'hl':sig(pos=-9),'rs85':sig(rs=85),'rs95':sig(rs=95),'dv90':sig(dv=90)}
print({k:int(x.sum()) for k,x in V.items()})
u=np.zeros(K,bool)
for x in V.values():u|=x.any(0)
J=np.where(u)[0];nm=[T[j] for j in J];print('names',len(J))
if not os.path.exists('ern.pkl'):
    base=[T[j] for j in np.where(V['base'].any(0))[0]]
    def g(t):
        for k in range(3):
            try:
                x=yf.Ticker(t).get_earnings_dates(limit=100);return t,None if x is None else [str(z) for z in x.index]
            except Exception:time.sleep(2+3*k)
        return t,None
    with ThreadPoolExecutor(4) as ex:pickle.dump(dict(ex.map(g,base)),open('ern.pkl','wb'))
E_=pickle.load(open('ern.pkl','rb'));print('earn miss',[t for t in E_ if not E_[t]])
nx=np.full((N,len(J)),999,np.int32)
for c,t in enumerate(nm):
    if E_.get(t):
        e=sorted({int(idx.searchsorted(pd.Timestamp(pd.Timestamp(x).date())+pd.Timedelta(days=int(pd.Timestamp(x).hour>=12)))) for x in E_[t]})
        e=np.array(e);p=np.searchsorted(e,np.arange(N),side='right');ok=p<len(e);nx[ok,c]=e[p[ok]]-np.arange(N)[ok]
def health(s,lo=0.,hi=.015):
    sm=np.zeros(N);ct=np.zeros(N)
    for i,j in zip(*np.where(s)):
        if i+10<N and C[i+10,j]==C[i+10,j]:sm[i]+=C[i+10,j]/C[i,j]-1;ct[i]+=1
    a,b=np.cumsum(sm),np.cumsum(ct);g=True;o=np.ones(N,bool)
    for i in range(73,N):
        k=b[i-10]-b[i-73]
        if k>=5:
            z=(a[i-10]-a[i-73])/k
            if g and z<lo:g=False
            elif not g and z>hi:g=True
        o[i]=g
    return o
near=QC/pd.Series(QC).rolling(252).max().to_numpy()-1
pickle.dump(dict(idx=idx,nm=nm,O=O[:,J],H=H[:,J],L=L[:,J],C=C[:,J],EL=Z['el21'][:,J],VC=Z['vc'][:,J],R=Z['r189'][:,J],V={k:x[:,J] for k,x in V.items()},nx=nx,GOOD=health(V['health']),W=W,Wc=cen['target'],FULL=np.asarray(cen['full'],bool),near=near,REG=REG,TO=f.to.to_numpy(),TC=f.tc.to_numpy(),QC=QC),open('d.pkl','wb'))
