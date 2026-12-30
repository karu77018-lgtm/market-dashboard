from e2 import *
SZ=lambda b,n=1/12,c=.02:np.where(near>=-c,n,b);nm=D['nm']
SHf=lambda w,c:np.where(FULL,1.,np.where(GOOD,0.,np.where(near>=-c,w,1.)))
V={'今(+10%ずれ)':{},'上限50%':dict(cap=.5),'上限60%':dict(cap=.6),'上限100%':dict(cap=1.),'初回25%':dict(SZ=SZ(.25)),'初回25%+上限50%':dict(SZ=SZ(.25),cap=.5),'初回30%+上限50%':dict(SZ=SZ(.3),cap=.5),'初回25%+50%+高値4%':dict(SZ=SZ(.25),cap=.5,SH=SHf(.75,.04)),'高値圏4%':dict(SH=SHf(.75,.04)),'20%未満見送り':dict(force=False,drift=.2),'上限50%+20%見送り':dict(cap=.5,force=False,drift=.2),'50%刻み':dict(WT=np.round(W*2)/2)}
# 各銘柄の寄与
base=cg(go()[0]);con=[]
use=np.where((S0&GATE).any(0))[0]
for k in use:
    m=np.ones(K,bool);m[k]=False;con.append((base-cg(go(mask=m)[0]),nm[k],k))
con.sort(reverse=True);print('寄与上位',[(a[1],round(a[0]*100,1)) for a in con[:8]])
top=[a[2] for a in con[:8]]
rng=np.random.default_rng(11);MK=[rng.random(K)<.75 for _ in range(100)]
def mm(ks):
    m=np.ones(K,bool);m[ks]=False;return m
res={}
for n,kw in V.items():
    e,x=go(**kw);s=st(e);r=[cg(go(**kw,mask=mm(top[:k]))[0])*100 for k in(1,3,5,8)];g=np.array([st(go(**kw,mask=m)[0]) for m in MK]);so=st(go(**kw,SH=np.zeros(N))[0]) if 'SH' not in kw else (0,0)
    y=e.groupby(e.index.year).last();y=(y/y.shift().fillna(1)-1)*100;ds=[cg(go(**kw,a=str(a.date()))[0])*100 for a in idx[[700,900,1300,1700,2200,2700]]]
    d=e.pct_change();res[n]=(s,r,g,y,ds)
    B=res['今(+10%ずれ)']
    print(f"{n:18}",np.round(s,1),'大当たり1/3/5/8抜き',np.round(np.array(r)-B[1],1),'100回勝%.0f%% 差中央%+.1f DD差%+.1f'%((g[:,0]>B[2][:,0]).mean()*100,np.median(g[:,0]-B[2][:,0]),np.median(g[:,1]-B[2][:,1])),'株だけ',np.round(so[:2],1),'年勝',int((y>B[3]).sum()),'開始日勝',sum(a>b for a,b in zip(ds,B[4])),'最悪日%.1f%%'%(d.min()*100),'注文%.0f'%x[1],flush=True)
print(pd.DataFrame({n:res[n][3] for n in('今(+10%ずれ)','上限50%','初回25%','初回25%+上限50%')}).round(0).T.to_string())
# 突然の大穴：保有中の寄りで-40%が年0.3回起きた場合の粗い影響
for n,c in(('40%',.4),('50%',.5)):print('1銘柄上限',n,'で-40%の窓 → 口座',f'{-.4*c:.0%}')
