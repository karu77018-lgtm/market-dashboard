from lib import *
import ctypes,itertools,pickle,glob,gc
lb=ctypes.CDLL('./sim.so');P=np.ctypeslib.ndpointer
lb.run.argtypes=[ctypes.c_int,P(np.int32),P(np.int32),ctypes.c_int]+[P(np.float64)]*6+[P(np.float64),P(np.int32)]
NM=['地合い','テンプレ','値幅','出来高','当日前日','UD比','安値から','週足SAR','HL位置','売買代金','RS189']
p=parts();F=np.stack([~np.broadcast_to(REG[:,None],(N,K)),~(p['ma']&p['hi']),~p['vc'],~p['vd'],~(p['chg']&p['prev']),~p['ud'],~p['low'],~p['sar'],~p['hl'],~(p['dv']&p['liq']),~p['rs']])
i0=np.searchsorted(idx,pd.Timestamp('2015-01-01'));base=np.isfinite(C)&np.isfinite(Z['m200'])&Z['liq'].astype(bool);base[:i0]=False;base[N-15:]=False
code=np.zeros((N,K),np.int16)
for k in range(11):code|=(F[k].astype(np.int16)<<k)
nf=F.sum(0).astype(np.int8);del F,p;gc.collect()
I,J=np.where(base&(nf<=3)&((code&2)==0)|base&(nf<=2));cd=code[I,J];n_=nf[I,J];print('候補日',len(I))
o=np.lexsort((I,J,cd));I,J,cd,n_=I[o],J[o],cd[o],n_[o]
keep=np.zeros(len(I),bool);lj=lc=-1;li=-99
for a in range(len(I)):
    if J[a]!=lj or cd[a]!=lc or I[a]-li>=10:keep[a]=True;lj,lc,li=J[a],cd[a],I[a]
I,J,cd,n_=I[keep],J[keep],cd[keep],n_[keep];print('10日間隔',len(I))
f=lambda a:np.ascontiguousarray(a.T.astype(np.float64))
EL=pd.DataFrame(L.astype(np.float64)).ewm(span=21,adjust=False).mean().to_numpy()
w0=np.array([1/12 if QC[i]>=.98*np.nanmax(QC[max(0,i-251):i+1]) else .2 for i in range(N)])
R=np.empty(len(I));D=np.empty(len(I),np.int32);lb.run(len(I),I.astype(np.int32),J.astype(np.int32),N,f(O),f(H),f(L),f(C),f(EL),w0,R,D);del EL;gc.collect()
# 参考の3つ
tr=np.fmax(H-L,np.fmax(abs(H-np.vstack([H[:1]*np.nan,C[:-1]])),abs(L-np.vstack([H[:1]*np.nan,C[:-1]]))));atr=pd.DataFrame(tr).ewm(alpha=1/14,adjust=False).mean().to_numpy(np.float32);AX=((C/Z['m50']-1)/(atr/C))[I,J];del tr,atr
sp=(spy.Close if hasattr(spy,'Close') else spy).reindex(idx).to_numpy();RS=(C/sp[:,None]).astype(np.float32);RH=pd.DataFrame(RS).rolling(252,min_periods=200).max().to_numpy(np.float32);RL=(RS/RH)[I,J];del RS,RH
lq=Z['liq'].astype(bool);BR=((lq&(C>Z['m50'])).sum(1)/np.maximum(lq.sum(1),1))[I]
VV=np.full((N,K),np.nan,np.float32);ti={t:k for k,t in enumerate(T)}
for fn in glob.glob('raw/*.pkl'):
    for t,x in pickle.load(open(fn,'rb')).items():
        if t in ti:VV[:,ti[t]]=x.Volume.reindex(idx).to_numpy(np.float32)
v50=pd.DataFrame(VV).rolling(50).mean().to_numpy(np.float32);with_=np.vstack([C[:1]*np.nan,C[:-1]])
sd=(C<with_)&(VV>=v50)&(H>L)&((C-L)/np.maximum(H-L,1e-9)<=.4);SD=pd.DataFrame(sd.astype(np.float32)).rolling(25).sum().to_numpy(np.float32)[I,J]
E=pd.DataFrame(dict(i=I,j=J,cd=cd,n=n_,R=R,D=D,ax=AX,rl=RL,br=BR,sd=SD,y=yr[I],t=np.array(T)[J],chg=Z['chg'][I,J],vc=Z['vc'][I,J],vd=Z['vd'][I,J],ud=Z['ud'][I,J],lo=(C/Z['lo']-1)[I,J],dvp=Z['dvp'][I,J],rsp=Z['rsp'][I,J],hi=(C/Z['hi'])[I,J])).dropna(subset=['R']);E.to_pickle('nc.pkl')
nm=lambda c:'＋'.join(NM[k] for k in range(11) if c>>k&1) or 'なし'
def st(q):
    r=q.R.to_numpy();a,b=r[q.y<=2020],r[q.y>2020];s=np.sort(r)[::-1];k=max(1,int(len(r)*.03));return f"{len(r):5d}件 {r.mean():+.2f} 前{a.mean() if len(a) else 0:+.2f} 後{b.mean() if len(b) else 0:+.2f} 上位3%抜き{s[k:].mean():+.2f} 勝{(r>0).mean()*100:.0f}% +3R{(r>=3).mean()*100:.0f}%"
if __name__=='__main__':
    print('全部そろう',st(E[E.n==0]));
    for k in(1,2,3):print(f'{k}つ不足 合計',st(E[E.n==k]))
    print('--1つだけ不足')
    for c,q in sorted(E[E.n==1].groupby('cd'),key=lambda z:-z[1].R.mean()):print(f'{nm(c):<8}',st(q))
    print('--2つ不足（60件以上、平均の高い順）')
    G=[(c,q) for c,q in E[E.n==2].groupby('cd') if len(q)>=60]
    for c,q in sorted(G,key=lambda z:-z[1].R.mean())[:16]:print(f'{nm(c):<14}',st(q))
    print('  組の数',len(G))
