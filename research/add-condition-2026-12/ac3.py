exec(open('ac2.py').read().split("print(body[:200])")[0])
body=body.replace('PM[i,jj]','PM[i,j]')
a='                pa[p]=0\n        # new entries';assert body.count(a)==1
body=body.replace(a,'                if SA==1 and pa[p]>0:st[p]=max(st[p],en[p])\n'+a)
exec('@nb.njit\n'+body)
import pickle,glob
co=G['cols'];Cx=lib.C[:,co];Hx=lib.H[:,co];Lx=lib.L[:,co];Zc=lambda k:lib.Z[k][:,co]
VV=np.full(Cx.shape,np.nan,np.float32);ti={lib.T[c]:k for k,c in enumerate(co)}
for fn in glob.glob('raw/*.pkl'):
    for t,x in pickle.load(open(fn,'rb')).items():
        if t in ti:VV[:,ti[t]]=x.Volume.reindex(lib.idx).to_numpy(np.float32)
v50=pd.DataFrame(VV).rolling(50).mean().to_numpy(np.float32);e21=pd.DataFrame(Cx).ewm(span=21,adjust=False).mean().to_numpy(np.float32)
ONE=np.ones(Cx.shape,bool)
def sx(c,PM=ONE,SA=0,drop=None):
    h,m=sel(c)
    if drop is not None:h=h&drop[ej];m=m&drop[ej]
    g=health(h,ei,E_['r10'],N,int(c['win']),c['rec'],5,10);near=G['near'];s=int(c['sl']);fu=G['FU'][s]
    sh=np.where(fu,1.,np.where(g,c['good'],c['bad']*np.where(near<=c['nc'],c['nk'],1.)));sz=np.where(near<=c['szc'],c['size']*c['szk'],c['size'])
    eq,nt,ex=run2(PM,SA,m,ei,ej,G['O'],G['L'],G['C'],G['EL'][c['el']],G['RG'][c['rg']],sh,G['FO'][s],G['FC'][s],sz,i15,int(c['slots']),c['scap'],c['ncap'],c['stop'],c['trail'],c['a1'],c['a2'],c['addk'],.001)
    md,ul,d20,B,BD,yb,w=stats(eq,YR[i15:],BLK[i15:]);T=len(eq)/252
    return dict(at=(w**(1/T)-1)*100,dd=md*100,nt=nt/T,**{f'b{q}':(np.exp(B[q]/3)-1)*100 for q in range(4)})
print('照合',float(sim(CUR)['at']),float(sx(CUR)['at']))
rng=np.random.default_rng(5);JB=[jit(CUR,rng) for _ in range(400)];base=None
fx=lambda a,b,k=1.:dict(a1=a,a2=b,addk=k)
V={'今 +10/+20':(fx(.1,.2),ONE,0),'なし':(fx(9,9),ONE,0),'+5/+10':(fx(.05,.1),ONE,0),'+8/+16':(fx(.08,.16),ONE,0),'+5/+20':(fx(.05,.2),ONE,0),'+7/+14':(fx(.07,.14),ONE,0),'+5だけ':(fx(.05,9),ONE,0),'+10だけ':(fx(.1,9),ONE,0),'+15/+30':(fx(.15,.3),ONE,0),'半分ずつ':(fx(.1,.2,.5),ONE,0),
 '値幅0.9以下の時だけ':(fx(.1,.2),Zc('vc')<=.9,0),'値幅1.0以下の時だけ':(fx(.1,.2),Zc('vc')<=1.,0),'出来高が平均以上の時だけ':(fx(.1,.2),VV>=v50,0),'出来高が平均未満の時だけ':(fx(.1,.2),VV<v50,0),'21EMAから8%以上の時だけ':(fx(.1,.2),Cx/e21>=1.08,0),'RS上位10%の時だけ':(fx(.1,.2),Zc('rsp')>=90,0),'高値引けの時だけ':(fx(.1,.2),(Cx-Lx)>=.5*(Hx-Lx),0),'足したら損切りを買値へ':(fx(.1,.2),ONE,1),'+5/+10で買値へ':(fx(.05,.1),ONE,1)}
for n,(o,pm,sa) in V.items():
    pm=np.ascontiguousarray(pm);p=sx(dict(CUR,**o),pm,sa);R=pd.DataFrame([sx(dict(q,**o),pm,sa,d) for q,d in JB])
    if base is None:base=R
    d=R['at']-base['at'];print(f"{n:<16} そのまま{p['at']:.0f}%/{p['dd']:.0f} ｜{R['at'].median():.1f}% 下位1割{R['at'].quantile(.1):.1f} DD{R.dd.median():.0f}/{R.dd.quantile(.1):.0f} 勝つ{(d>0).mean()*100:.0f}% 差{d.median():+.1f} 期間差{[int(round((R[f'b{q}']-base[f'b{q}']).median())) for q in range(4)]}",flush=True)
