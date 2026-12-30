from e import *
rng=np.random.default_rng(7);MK=[rng.random(K)<.8 for _ in range(80)]
V=D['V'];z=np.zeros(N);dif=lambda c:np.where(FULL,1.,np.where(GOOD,0.,c))
from itertools import product
def yrs(e):
    y=e.groupby(e.index.year).last();return (y/y.shift().fillna(1)-1)
G={'今のルール':{},
'■初回の金額':None,'一律1/6':dict(SZ=np.full(N,1/6)),'一律20%':dict(SZ=np.full(N,.2)),'一律1/12':dict(SZ=np.full(N,1/12)),'一律25%':dict(SZ=np.full(N,.25)),
'■買い増し':None,'条件なし':dict(vcmax=99),'買い増しなし':dict(a1=99,a2=99),'+10%だけ':dict(a2=99),'+20%だけ':dict(a1=99),
'■TQQQ枠':None,'枠なし':dict(SH=z),'不調は常に100%':dict(SH=dif(1.)),'不調は75%':dict(SH=dif(.75)),'不調は50%':dict(SH=dif(.5)),'好調でも50%':dict(SH=np.where(FULL,1,np.where(GOOD,.5,SH0))),'常に100%':dict(SH=np.ones(N)),'真ん中1本':dict(WT=Wc),
'■入る条件':None,'決算ゲートなし':dict(gate=False),'UD比なし':dict(S=V['ud'],gate=False),'安値+100%なし':dict(S=V['low'],gate=False),'週足SARなし':dict(S=V['sar'],gate=False),'値幅縮小なし':dict(S=V['vc'],gate=False),'出来高減なし':dict(S=V['vd'],gate=False),'RS上位5%':dict(S=V['rs95'],gate=False),'RS上位15%':dict(S=V['rs85'],gate=False),'200日線の停止なし':dict(reg=np.ones(N,bool)),
'■売り':None,'損切り-5%':dict(stop=.05),'損切り-6%':dict(stop=.06),'損切り-10%':dict(stop=.10),'損切り-12%':dict(stop=.12),'高値-15%なし':dict(trail=.99),'高値-10%':dict(trail=.10),'高値-20%':dict(trail=.20),'21EMA売りなし':dict(ex=False),'21EMA割れ2日続き':dict(conf=2),
'■枠の微調整':None,'10%ずれたら':dict(drift=.1)}
def run(kw):
    out=[]
    for c in(dict(mode=1,slip=0.),dict()):
        e,x=go(**kw,**c);out.append((e,x))
    m=np.array([st(go(**kw,mask=k)[0]) for k in MK]);return out,m
B=None;Bg=None
print(f"{'':16} 旧年率 新年率 DD  前半 後半 手数料 売買 勝率| 差(新) 差(旧) 80回勝 年勝")
for n,kw in G.items():
    if kw is None:print(n);continue
    o,m=run(kw);a=st(o[0][0]);b=st(o[1][0]);x=o[1][1]
    if B is None:B=(a,b,m,yrs(o[1][0]));bg=run(dict(gate=False));Bg=(st(bg[0][0][0]),st(bg[0][1][0]),bg[1],yrs(bg[0][1][0]))
    Q=Bg if (kw.get('gate') is False and n!='決算ゲートなし') else B
    print(f"{n:16} {a[0]:5.1f} {b[0]:5.1f} {b[1]:5.1f} {b[2]:5.1f} {b[3]:5.1f} {x[0]*100:4.1f} {x[2]:4.0f} {x[3]:.0%}| {b[0]-Q[1][0]:+5.1f} {a[0]-Q[0][0]:+5.1f} {(m[:,0]>Q[2][:,0]).mean():4.0%} DD差{np.median(m[:,1]-Q[2][:,1]):+.1f} {(yrs(o[1][0])>Q[3]).sum()}/12 前{b[2]-Q[1][2]:+.1f} 後{b[3]-Q[1][3]:+.1f}",flush=True)
