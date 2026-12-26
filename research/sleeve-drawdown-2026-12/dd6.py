exec(open('dd5.py').read().split("v3,v5=")[0])
def q(e):t=three(e);return t[0],t[1],dd5(e),t[2],t[4]
hm=lambda x,m:FM(np.where(dist<=x,m,1.));R=[]
def go4(m,cap,**k):return acct(W0*m,stock_cap=cap,**k)
for x,m in((0,1),(.02,.67),(.025,.67),(.03,.75),(.03,.67),(.03,.5),(.035,.67),(.035,.5),(.04,.67)):
    for cap in(.8,.9,1.):
        e=go4(hm(x,m) if x else FM(np.ones(len(Lx))),cap);R.append((f'{"今の枠" if not x else f"高値{x:.1%}内×{m}"} 株上限{cap:.0%}',*q(e),float(np.sqrt(((e/e.cummax()-1)**2).mean())*100)))
print(pd.DataFrame(R,columns=['nm','年率','DD','DD5','15-20','21-26','ulcer']).set_index('nm').round(1).to_string())
C1={'今':(FM(np.ones(len(Lx))),.8),'株上限100%':(FM(np.ones(len(Lx))),1.),'高値3%×.67':(hm(.03,.67),.8),'高値3%×.67+株100%':(hm(.03,.67),1.),'高値3.5%×.5+株100%':(hm(.035,.5),1.),'高値3%×.75+株100%':(hm(.03,.75),1.)}
rng=np.random.default_rng(5);hs=sig(ud=99,low=-1)
src=open('dd5.py').read();exec(src[src.index('def share('):src.index('SH=[')])
SH=[share(int(63*rng.uniform(.75,1.25)),int(round(10*rng.uniform(.75,1.25))),.015*rng.uniform(.75,1.25),int(rng.integers(4,7))) for _ in range(40)];WW=[W0,FF['center'].fillna(0).to_numpy(float),FF['avg'].fillna(0).to_numpy(float)]
J={k:np.array([q(acct(WW[n%3]*m,share=x,mask=SUB[n],stock_cap=c)) for n,x in enumerate(SH)]) for k,(m,c) in C1.items()}
for k,x in J.items():d=x-J['今'];print('設定＋銘柄8割ずらし',k.ljust(18),'中央 年率/DD/DD5/前/後',np.median(x,0).round(1),'| 差',np.median(d,0).round(1),'| 上の割合',(d>0).mean(0).round(2))
lg=[];go3(log=lg,sleeve=False,stock_cap=1.);top=pd.DataFrame([(z[1],z[3]/z[4]) for z in lg]).groupby(0)[1].sum().sort_values(ascending=False).index[:15]
for k,(m,c) in list(C1.items())[1:]:
    d=[]
    for j in top:
        mm=np.ones(K,bool);mm[j]=False;a,b=q(acct(W0*m,mask=mm,stock_cap=c)),q(acct(W0*C1['今'][0],mask=mm));d.append((T[j],*(np.array(a)-np.array(b))))
    d=pd.DataFrame(d,columns=['t','年率','DD','DD5','前','後']).set_index('t');print(k,'1銘柄抜き最悪',d.min().round(1).to_dict(),d['年率'].idxmin())
yr_=lambda x:((lambda y:(y/y.shift().fillna(1)-1)*100)(x.groupby(x.index.year).last())).round(0).astype(int);dy=lambda x:x.groupby(x.index.year).apply(lambda z:(z/z.cummax()-1).min()*100).round(0).astype(int)
print(pd.DataFrame({k+a:f(acct(W0*m,stock_cap=c)) for k,(m,c) in C1.items() for a,f in((' 年',yr_),(' DD',dy))}).T.to_string())
st0=[f'{y}-{m}-02' for y in range(2015,2026) for m in('01','07')];a=np.array([[q(acct(W0*m,stock_cap=c,start=s_))[:2] for k,(m,c) in C1.items()] for s_ in st0]);print('開始日別 今より年率が上/DDが浅い',{k:(int((a[:,i,0]>a[:,0,0]).sum()),int((a[:,i,1]>=a[:,0,1]).sum())) for i,k in enumerate(C1)},'of',len(st0))
