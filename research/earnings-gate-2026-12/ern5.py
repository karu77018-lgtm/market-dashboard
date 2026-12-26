import contextlib,io
src=open('ac3.py').read();src=src[:src.index("V={'今 +10/+20'")]
exec(src)
from ern2 import ev,D
idn=pd.DatetimeIndex(lib.idx).tz_localize(None).normalize()
nm=np.array([lib.T[c] for c in co]);hh,mm=sel(CUR);use=set(nm[ej[mm]]);print('今の条件の銘柄',len(use),'決算なし',sorted(use-set(D))[:20])
need=set()
for q,d in JB:
    h,m=sel(q);need|=set(nm[ej[m]])
miss=sorted(need-set(D));print('設定をずらした時の銘柄',len(need),'未取得',len(miss))
if miss:
    import yfinance as yf,time
    from concurrent.futures import ThreadPoolExecutor
    def f(t):
        for k in range(3):
            try:
                x=yf.Ticker(t).get_earnings_dates(limit=100);return t,None if x is None else [str(z) for z in x.index]
            except Exception as e:time.sleep(2+3*k)
        return t,None
    with ThreadPoolExecutor(4) as ex:
        for t,r in ex.map(f,miss):D[t]=r
    pickle.dump(D,open('ern.pkl','wb'));print('取れない',[t for t in miss if not D[t]])
EV={t:np.array([b for a,b,h in ev(t)]) for t in need|use};nx=np.full(len(ei),999)
for k in range(len(ei)):
    e=EV.get(nm[ej[k]])
    if e is not None and len(e):
        q=np.searchsorted(e,ei[k],side='right')
        if q<len(e):nx[k]=e[q]-ei[k]
src2=open('ac3.py').read();i=src2.index('def sx(');j=src2.index("print('照合'");f2=src2[i:j].replace('def sx(c,PM=ONE,SA=0,drop=None):','def sy(c,KE,PM=ONE,SA=0,drop=None):').replace('    g=health(','    m=m&KE\n    g=health(',1);exec(f2)
PMv=np.ascontiguousarray(Zc('vc')<=.9);A1=np.ones(len(ei),bool);base=None;r2=np.random.default_rng(9)
nxa=np.full(Cx.shape,999,np.int32)
for t,e in EV.items():
    c=np.where(nm==t)[0][0];q=np.searchsorted(e,np.arange(len(idn)),side='right') if len(e) else None
    if q is not None:
        ok=q<len(e);nxa[ok,c]=e[q[ok]]-np.arange(len(idn))[ok]
V={'決算を見ない（今）':(A1,PMv)}
for d_ in(1,2,3,5,7,10,14):V[f'{d_}日以内は買わない']=(nx>d_,PMv)
p7=((nx<=7)&mm).sum()/mm.sum();print('今の条件で7日以内の割合',round(p7,3))
for k in range(3):V[f'同じ割合を適当に外す{k+1}']=(r2.random(len(ei))>p7,PMv)
V['決算後1〜10日だけ外す(参考)']=(A1,PMv)
V.pop('決算後1〜10日だけ外す(参考)')
V['7日以内は買い増しもしない']=(nx>7,np.ascontiguousarray(PMv&(nxa>7)));V['7日以内は買い増しだけしない']=(A1,np.ascontiguousarray(PMv&(nxa>7)))
for n,(ke,pm) in V.items():
    p=sy(CUR,ke,pm);R=pd.DataFrame([sy(q,ke,pm,0,d) for q,d in JB])
    if base is None:base=R
    d=R['at']-base['at'];print(f"{n:<16} そのまま{p['at']:.1f}%/{p['dd']:.0f} ｜{R['at'].median():.1f}% 下位1割{R['at'].quantile(.1):.1f} DD{R.dd.median():.0f}/{R.dd.quantile(.1):.0f} 勝つ{(d>0).mean()*100:.0f}% 差{d.median():+.1f} 期間差{[int(round((R[f'b{q}']-base[f'b{q}']).median())) for q in range(4)]}",flush=True)
X=pd.read_pickle('ern_x.pkl');
for n,Y in(('本命',X[X.cd==0]),('本命+黄',X)):
    for lb_,z in(('7日以内',Y[Y.nx<=7]),('8日以上',Y[Y.nx>7]),('10日以内',Y[Y.nx<=10]),('5日以内',Y[Y.nx<=5])):
        s=np.sort(z.R)[::-1];k=max(1,round(len(z)*.03));print(n,lb_,len(z),'平均%+.2f 上位3%%抜き%+.2f 勝率%.0f%% 前%+.2f 後%+.2f'%(z.R.mean(),s[k:].mean(),(z.R>0).mean()*100,z.R[z.y<=2020].mean(),z.R[z.y>2020].mean()))
