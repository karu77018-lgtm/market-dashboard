from rob import *
import lib
Lc=lib.C;idx=lib.idx;N0,K0=Lc.shape
wk=pd.PeriodIndex(idx,freq='W-FRI').asi8;ch=np.r_[np.where(wk[1:]!=wk[:-1])[0],N0-1];wn=np.searchsorted(ch,np.arange(N0));last=np.where(np.arange(N0)==ch[wn],wn,wn-1)
Cw=pd.DataFrame(Lc[ch][:,G['cols']].astype(float)).ffill(limit=2);mm=Cw.rolling(30).mean();s2=((Cw>mm)&(mm>=mm.shift(4))).to_numpy()
o=np.zeros(s2.shape,np.int32)
for i in range(1,len(s2)):o[i]=np.where(s2[i],o[i-1]+1,0)
W2=o[last[ei],ej]
def sim5(c,ft,drop=None,order=None):
    h,m=sel(c)
    if isinstance(ft,str):  # 初期だけ条件を緩める
        e=E_;b=(e['vc']<=1.1)&(e['vd']<=1.2)&(e['chg']<np.float32(.06))&(e['prev']<=np.float32(.06))&(e['hi']>=c['hi'])&(e['dvp']>=92.5)&(e['rsp']>=85)&~(e['pos']<c['pos'])&~(e['ud']>=1.6)&~(e['low']<.75)&(e['sar']>=0);m=m|(b&(W2>0)&(W2<8))
    elif ft is not None:m=m&ft
    E1,E2,M=ei,ej,m
    if order is not None:q=np.lexsort((np.arange(len(ei)),order,ei));E1,E2,M=ei[q],ej[q],m[q]
    if drop is not None:h=h&drop[ej];M=M&drop[E2]
    g=health(h,ei,E_['r10'],N,int(c['win']),c['rec'],5,10);near=G['near'];s=int(c['sl']);fu=G['FU'][s]
    sh=np.where(fu,1.,np.where(g,c['good'],c['bad']*np.where(near<=c['nc'],c['nk'],1.)));sz=np.where(near<=c['szc'],c['size']*c['szk'],c['size'])
    eq,nt,ex=run(M,E1,E2,G['O'],G['L'],G['C'],G['EL'][c['el']],G['RG'][c['rg']],sh,G['FO'][s],G['FC'][s],sz,i15,int(c['slots']),c['scap'],c['ncap'],c['stop'],c['trail'],c['a1'],c['a2'],c['addk'],.001)
    md,ul,d20,B,BD,yb,w=stats(eq,YR[i15:],BLK[i15:]);T=len(eq)/252
    return dict(at=(w**(1/T)-1)*100,dd=md*100,nt=nt/T,**{f'b{k}':(np.exp(B[k]/3)-1)*100 for k in range(4)})
V={'今のルール':(None,None),'初期だけ(7週まで)':(W2<8,None),'初期と中期だけ(21週まで)':(W2<22,None),'40週以上は買わない':(W2<40,None),'後期だけ(22週以上)':(W2>=22,None),'同じ日は初期を先に':(None,np.where(W2<8,0,np.where(W2<22,1,2))),'初期だけ条件を緩めて追加':('加える',None)}
rng=np.random.default_rng(5);JB=[jit(CUR,rng) for _ in range(400)];base=None
for n,(f,q) in V.items():
    p=sim5(CUR,f,order=q);R=pd.DataFrame([sim5(z,f,d,q) for z,d in JB])
    if base is None:base=R
    d=R['at']-base['at'];print(f"{n:<14} そのまま{p['at']:.0f}% ｜{R['at'].median():.1f}% 下位1割{R['at'].quantile(.1):.1f} DD{R.dd.median():.0f} 勝つ{(d>0).mean()*100:.0f}% 差{d.median():+.1f} 期間差{[int(round((R[f'b{k}']-base[f'b{k}']).median())) for k in range(4)]} 年{R.nt.median():.0f}回")
