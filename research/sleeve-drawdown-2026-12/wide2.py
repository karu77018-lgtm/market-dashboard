from eng3 import *
B=(np.array([three(go3(mask=m,sleeve=False)) for m in SUB]),np.array([three(go3(mask=m)) for m in SUB]))
X={h:ext_(0,h) for h in(100,125,150,175,200,250,300)};V=[('今',{})]
for h in X:V.append((f'{h}位 1/6×3 高値2%内なし',dict(ext=X[h],xgate=near>.02,xs=1/6,xcap=.6)))
for xs in(1/12,.125,.2):V.append((f'150位 {xs*100:.0f}%×3',dict(ext=X[150],xgate=near>.02,xs=xs,xcap=.6)))
for xn in(1,2,4):V.append((f'150位 1/6×{xn}',dict(ext=X[150],xgate=near>.02,xs=1/6,xn=xn,xcap=.6)))
for c in(.01,.015,.025,.03):V.append((f'150位 1/6×3 高値{c:.1%}内なし',dict(ext=X[150],xgate=near>c,xs=1/6,xcap=.6)))
D=pd.DataFrame([row3(n,B,**k) for n,k in V]).set_index('nm');pd.set_option('display.width',300,'display.max_columns',40);print(D.round(1).to_string())
best=dict(ext=X[150],xgate=near>.02,xs=1/6,xcap=.6);lg=[];go3(log=lg,sleeve=False,**best)
top=pd.DataFrame([(z[1],z[3]/z[4]) for z in lg]).groupby(0)[1].sum().sort_values(ascending=False).index[:20];d=[]
for j in top:
    m=np.ones(K,bool);m[j]=False;a,b=three(go3(mask=m,**best)),three(go3(mask=m));c,e=three(go3(mask=m,sleeve=False,**best)),three(go3(mask=m,sleeve=False));d.append((T[j],a[0]-b[0],a[4]-b[4],c[0]-e[0],c[4]-e[4]))
print('1銘柄抜き(枠込 全,後半,株 全,後半) 最悪',pd.DataFrame(d).set_index(0).min().round(1).tolist(),d[:3])
yr_=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(0)
print(pd.DataFrame({'今 枠込':yr_(go3()),'広げる 枠込':yr_(go3(**best)),'今 株':yr_(go3(sleeve=False)),'広げる 株':yr_(go3(sleeve=False,**best))}).T.to_string())
# 前回の28.5%：同じ銘柄群で買う順番だけ変える
s=nb&(RKD<=150);k=dict(sizef=lambda i,j:CORE[i]);print('RS順',np.round(three(go2(by=ord_by(s),**k)),1));r=np.random.default_rng(4)
R=[three(go2(by=ord_by(s,r.random(C.shape).astype('float32')),**k)) for _ in range(60)];print('順番をランダム',np.percentile([x[0] for x in R],[5,50,95]).round(1),'後半',np.percentile([x[4] for x in R],[5,50,95]).round(1));print('代金順',np.round(three(go2(by=ord_by(s,Z['dvp']),**k)),1))
