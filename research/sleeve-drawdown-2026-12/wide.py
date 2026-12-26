from eng3 import *
B=(np.array([three(go3(mask=m,sleeve=False)) for m in SUB]),np.array([three(go3(mask=m)) for m in SUB]))
print('一致確認',np.round(three(go3(sleeve=False)),1),np.round(three(go3()),1))
G=~(SHARE>0);X={h:ext_(0,h) for h in(100,125,150,200,300)};V=[('今',{}),('単純に150位まで(同じ枠・同じ大きさ20%)',dict(ext=X[150],shared=True,xs=.2,xcap=.8))]
for gn,g in(('いつでも',None),('好調時だけ',G)):
    for h in(100,125,150,200,300):V.append((f'{h}位 別3枠1/12 {gn}',dict(ext=X[h],xgate=g)))
for xs in(.05,1/12,.125,1/6,.2):
    for xn in(2,3,6):
        V.append((f'150位 {xs*100:.0f}%×{xn}枠 好調時',dict(ext=X[150],xgate=G,xs=xs,xn=xn,xcap=min(.6,xs*xn*2))))
V+=[('150位 1/12×3 好調・買い増しなし',dict(ext=X[150],xgate=G,xadd=False)),('150位 1/12×3 好調・高値2%内は買わない',dict(ext=X[150],xgate=G&(near>.02))),('150位 1/6×3 好調・高値2%内は買わない',dict(ext=X[150],xgate=G&(near>.02),xs=1/6,xcap=.6)),('150位 1/6×3 いつでも・高値2%内は買わない',dict(ext=X[150],xgate=(near>.02),xs=1/6,xcap=.6))]
D=pd.DataFrame([row3(n,B,**k) for n,k in V]).set_index('nm');pd.set_option('display.width',300,'display.max_columns',40);print(D.round(1).to_string());D.to_pickle('wide.pkl')
# 広げた分だけの単独成績
x=nb&~COREM&REG[:,None];x[:idx.searchsorted(pd.Timestamp('2015-01-02'))]=False
for lo,hi in((0,100),(100,150),(150,200),(200,300),(300,600)):
    m=x&(RKD>lo)&(RKD<=hi)
    for n,g in(('全部',np.ones(N,bool)),('好調',G),('不調',~G),('高値2%内',near<=.02),('それ以外',near>.02)):
        z=ps(persig(m&g[:,None]));print(lo,hi,n,{a:round(float(b),1) for a,b in z.items()})
