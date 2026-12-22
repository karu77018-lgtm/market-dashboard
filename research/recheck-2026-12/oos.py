exec(open('scan.py').read().replace("__name__=='__main__'","False"))
A=A[A.reg&A.ret.notna()].copy();A['ret']=A.ret.clip(upper=3);A['m']=A.date.dt.to_period('M');A['h']=np.where(A.date<'2021',1,2)
rng=np.random.default_rng(3)
# 連日の重複を除く: 同じ銘柄は10営業日空ける
A['i']=[pos_of[d] for d in A.date];keep=[];last={}
for r in A.sort_values('date').itertuples():
    if r.i-last.get((r.ticker,r.cur),-99)>=10:keep.append(r.Index);last[(r.ticker,r.cur)]=r.i
A=A.loc[keep];print('重複除去後',A.groupby(['cur','h']).size().to_dict())
def bs(a,k):
    g=[x for _,x in pd.DataFrame({'r':a.ret,'k':k,'m':a.m}).groupby('m')];o=[]
    sm=np.array([[x.r[x.k].sum(),x.k.sum(),x.r[~x.k].sum(),(~x.k).sum()] for x in g])
    for _ in range(2000):
        z=sm[rng.integers(0,len(sm),len(sm))].sum(0);o.append(z[0]/max(z[1],1)-z[2]/max(z[3],1))
    return (np.array(o)>0).mean()
C_={'値幅(ADR)':('adr',[.03,.035,.04,.045,.05],1),'過去189日の最大上昇日':('maxday',[.12,.14,.16,.18,.20],1),'QQQ高値からの距離':('qdd',[-.01,-.015,-.02,-.025,-.03],-1),'RS252':('rs252',[95,96,97,98],1),'日次ボラ63':('vol63',[.025,.03,.034,.038],1),'テーマ強さ':('thm',[.4,.5,.6,.7,.8],-1),'QQQ/200日線乖離':('qext200',[.08,.1,.113,.13],-1)}
for nm,(f,cs,s) in C_.items():
    print('##',nm)
    for c in cs:
        o=[]
        for cur in(True,False):
            a=A[(A.cur==cur)&A[f].notna()];k=(a[f]>=c) if s>0 else (a[f]<=c)
            o.append(f"{'今の本命' if cur else '落とした本命'} 残{k.mean():.0%} 前半{a.ret[k&(a.h==1)].mean()*100:+5.1f}対{a.ret[~k&(a.h==1)].mean()*100:+5.1f} 後半{a.ret[k&(a.h==2)].mean()*100:+5.1f}対{a.ret[~k&(a.h==2)].mean()*100:+5.1f} 確度{bs(a,k):.0%}")
        kk=(B[f]>=c) if s>0 else (B[f]<=c);t=T(B[kk]);R=np.array([T(B[rng.random(len(B))<kk.mean()]) for _ in range(40)])
        print(c,' | '.join(o),'| 全体',t.round(1).tolist(),'ランダムを上回る',(R[:,0]<t[0]).mean())
