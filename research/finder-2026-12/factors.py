import glob,sys,numpy as np,pandas as pd,numba as nb
sys.path.insert(0,'../../scripts')
Q=pd.concat([pd.read_pickle(f) for f in glob.glob('l/*.pkl')],axis=1)
Q=Q[Q.index<='2026-12-29']
g=lambda k:Q[k].loc[:,~Q[k].columns.duplicated()].sort_index(axis=1)
O,H,L,C,V=(g(k).astype(float) for k in('Open','High','Low','Close','Volume'))
spy,qqq=C['SPY'],C['QQQ'];cols=[t for t in C if t not in('SPY','QQQ')]
O,H,L,C,V=(x[cols] for x in(O,H,L,C,V))
R=lambda x,n,m=None:x.rolling(n,min_periods=m or n)
s50,s150,s200=(R(C,n).mean() for n in(50,150,200));hi=R(H,252,200).max();lo=R(L,252,200).min()
dv=R(C*V,50,40).mean();liq=(C>=10)&(dv>=20e6)&s200.shift(20).notna()
tt=(C>s50)&(s50>s150)&(s150>s200)&(s200>s200.shift(20))&(C>=.75*hi)
rk=lambda x:x.where(liq).rank(axis=1,pct=True)*100
rs189,rs63,rs21=(rk(C/C.shift(n)-1) for n in(189,63,21));dvp=rk(dv)
rl=C.div(spy,axis=0);top=R(rl,252).max();new=(rl>=top)&top.notna();gap=rl/top-1
up20=R(new.astype(float),20).max()>0;up5=R(new.astype(float),5).max()>0;up60=R(new.astype(float),60).max()>0
dr=H/L-1;vc=R(dr,10).mean()/R(dr,50).mean();adr=R(dr,20).mean()
v50=R(V,50).mean();vd=R(V,5).mean()/v50
ch=C/C.shift(1)-1
e21=C.ewm(span=21,adjust=False).mean();el=L.ewm(span=21,adjust=False).mean()
tr=np.maximum(H-L,np.maximum((H-C.shift(1)).abs(),(L-C.shift(1)).abs()));atr=R(tr,14).mean()
d21=C/e21-1;a21=(C-e21)/atr;d50=(C-s50)/atr
ud=R(V.where(C>C.shift(1),0.),50).mean()/R(V.where(C<C.shift(1),0.),50).mean()
dist=R(((ch<=-.002)&(V>V.shift(1))&(V>v50)).astype(float),25).sum()
clv=R(((C-L)/(H-L).replace(0,np.nan)),10,8).mean()
gate=(qqq>R(qqq,200).mean());g21=qqq>qqq.ewm(span=21,adjust=False).mean()
G=lambda s:pd.DataFrame(np.repeat(s.to_numpy()[:,None],len(cols),1),C.index,cols)
from swing_screener import psar_flags
sar=np.zeros(C.shape,bool);wk=C.index.to_period('W-FRI');ends=np.array([i==len(wk)-1 or wk[i]!=wk[i+1] for i in range(len(wk))])
endpos=np.where(ends)[0]
hw,lw,cw=H.groupby(wk).max(),L.groupby(wk).min(),C.groupby(wk).last()
wi=np.searchsorted(endpos,np.arange(len(C)),side='right')-1
for j,t in enumerate(cols):
    k=cw[t].notna().to_numpy();n=np.where(k)[0]
    if len(n)<12: continue
    f=np.zeros(len(k),bool);f[n]=psar_flags(hw[t].to_numpy()[n],lw[t].to_numpy()[n],cw[t].to_numpy()[n],.02,.02,.08)[0]
    sar[:,j]=np.where(wi>=0,f[np.maximum(wi,0)],False)
sar=pd.DataFrame(sar,C.index,cols)
@nb.njit
def trade(S,O,L,C,E,stop,fee):
    N,K=S.shape;I=[];J=[];RR=[];X=[]
    for j in range(K):
        t=0
        while t<N-1:
            if not S[t,j] or not O[t+1,j]>0: t+=1;continue
            p=O[t+1,j];sl=p*(1-stop);r=np.nan;x=N-1
            for u in range(t+1,N):
                if C[u,j]!=C[u,j]: continue
                if L[u,j]<=sl: r=min(O[u,j],sl)/p-1;x=u;break
                if C[u,j]<E[u,j]:
                    if u+1<N and O[u+1,j]>0: r=O[u+1,j]/p-1;x=u+1
                    else: r=C[u,j]/p-1;x=u
                    break
            if r!=r: r=C[N-1,j]/p-1 if C[N-1,j]==C[N-1,j] else 0.
            I.append(t);J.append(j);RR.append(r-fee);X.append(x);t=x
    return np.array(I),np.array(J),np.array(RR),np.array(X)
A=[x.to_numpy(float) for x in(O,L,C,el)];yr=C.index.year.to_numpy()
base=liq&G(gate)
def st(S,fee=.0099):
    i,j,r,x=trade(S.fillna(False).to_numpy(bool),*A,.08,fee)
    k=yr[i]>=2014;i,j,r=i[k],j[k],r[k];return i,j,r
def pf(r): return r[r>0].sum()/max(1e-9,-r[r<0].sum())
def line(n,S):
    i,j,r=st(S);a=yr[i]<=2020
    print(f'{n:<34} {len(r):6d}件 勝率{(r>0).mean()*100:3.0f}% 平均{r.mean()*100:+5.2f}% PF{pf(r):4.2f} 前{pf(r[a]):4.2f} 後{pf(r[~a]):4.2f} 損切{(r<-.075).mean()*100:3.0f}% 上位5除PF{pf(np.sort(r)[:-5]) if len(r)>20 else 0:4.2f}',flush=True)
import pickle
if __name__=='__main__':
    B=base&tt
    print(C.shape);line('流動性＋地合いOK',base);line('TT',B)
    F={'週足SAR○':sar,'RS線更新5日内':up5,'RS線更新20日内':up20,'RS線更新60日内':up60,'RS線3%内':gap>=-.03,'21EMA±1ATR':a21.abs()<=1,'21EMA 0〜+3%':(d21>=0)&(d21<=.03),'21EMA +3〜+8%':(d21>.03)&(d21<=.08),'21EMA +8%超':d21>.08,'値幅縮小0.9':vc<=.9,'値幅縮小0.8':vc<=.8,'出来高減0.9':vd<=.9,'RS189上位10%':rs189>=90,'RS189上位20%':rs189>=80,'RS63上位20%':rs63>=80,'代金上位5%':dvp>=95,'代金上位20%':dvp>=80,'主役株':(dvp>=95)&(rs189>=90),'UD1.4未満':ud<1.4,'安値2倍':C>=2*lo,'売り抜け3回以下':dist<=3,'売り抜け4回以上':dist>=4,'QQQ21EMA上':G(g21),'QQQ21EMA下':~G(g21),'当日+3%未満':ch<.03,'ADR3.5〜8%':(adr>=.035)&(adr<=.08),'終値位置0.45以下':clv<=.45}
    for n,f in F.items(): line('TT×'+n,B&f)
    U=B&sar&(vc<=.9)
    print('--- 要望の組');line('TT+SAR+縮小',U)
    for n,z in(('5日',up5),('20日',up20),('60日',up60)):
        for m,w in(('21EMA0〜3%',(d21>=0)&(d21<=.03)),('21EMA±1ATR',a21.abs()<=1),('21EMA0〜5%',(d21>=0)&(d21<=.05))): line(f'要望 更新{n} {m}',U&z&w)
    print('--- 要望＋1条件')
    W=U&up20&(d21>=-.01)&(d21<=.05);line('要望の芯',W)
    for n,f in F.items(): line(' ＋'+n,W&f)
    print('--- 主役株中心');M=B&(dvp>=95)&(rs189>=90)
    for n,f in F.items(): line('主役×'+n,M&f)
