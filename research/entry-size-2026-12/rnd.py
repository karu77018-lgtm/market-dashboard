from eng import *
G=REG[:,None];i15=idx.searchsorted(pd.Timestamp('2015-01-02'));b=sig()&G;b[:i15]=False
sel=sig(vc=9,vd=9,chg=9,prev=9,ud=99,low=-1,pos=0)&G;sel[:i15]=False
form=sig(vd=9)&G;form[:i15]=False
r=np.random.default_rng(5)
for nm,o in (('出来高1.1',dict(vd=1.1)),('出来高1.1+UD1.6',dict(vd=1.1,ud=1.6)),('値幅1.0',dict(vc=1.)),('値幅.95',dict(vc=.95))):
    x=sig(**o)&G;x[:i15]=False;ex=x&~b;m=int(ex.sum());pool=np.argwhere(sel&~b);yrs=yr[np.argwhere(ex)[:,0]];cnt=pd.Series(yrs).value_counts();py=yr[pool[:,0]]
    real=persig(ex).r.mean();e0=three(go(sig(**o)));ms=[];es=[];sl=[]
    for k in range(200):
        c=np.concatenate([r.choice(np.where(py==y)[0],min(n,(py==y).sum()),replace=False) for y,n in cnt.items()]);z=np.zeros_like(b);z[tuple(pool[c].T)]=True;ms.append(persig(z).r.mean());es.append(three(go(b|z))[0])
    print(nm,'追加シグナル日',m,'実際の平均',round(real,1),'ランダム(同じ年・同じ件数)',np.percentile(ms,[5,50,95]).round(1),'順位',round((np.array(ms)<real).mean()*100),'| 口座',round(e0[0],1),'ランダム',np.percentile(es,[5,50,95]).round(1),'順位',round((np.array(es)<e0[0]).mean()*100))
s=sig(vd=1.1)&~sig();print([(str(idx[i].date()),T[j],round(float(Z['vd'][i,j]),3)) for i,j in zip(*np.where(s)) if i>N-6])
