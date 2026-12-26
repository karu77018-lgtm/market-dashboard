from eng import *
import warnings;warnings.filterwarnings('ignore')
i15=idx.searchsorted(pd.Timestamp('2015-01-02'));G=REG[:,None]
rng=np.random.default_rng(7);SUB=[rng.random(K)<.8 for _ in range(60)]
b=sig();BT=[(three(go(b&m[None,:])),three(go(b&m[None,:],share=SHARE,fo=FO,fc=FC))) for m in SUB]
def row(nm,s,reg=None):
    g=(REG if reg is None else reg)[:,None];x=s&g;x[:i15]=False
    lg=[];e=three(go(s,reg=reg,log=lg));f=three(go(s,reg=reg,share=SHARE,fo=FO,fc=FC))
    add=x&~(b&G);t=ps(persig(add));al=ps(persig(x))
    # 新しい本命（前10営業日に同じ銘柄の本命なし）の年あたり件数、何か出た日の割合
    I,J=np.where(x);seen={};new=0
    for i,j in zip(I,J):
        if i-seen.get(j,-99)>10:new+=1
        seen[j]=i
    d=[];d2=[]
    for m,(p,q) in zip(SUB,BT):
        a=three(go(s&m[None,:],reg=reg));c=three(go(s&m[None,:],reg=reg,share=SHARE,fo=FO,fc=FC));d.append((a[0]-p[0],a[2]-p[2],a[4]-p[4]));d2.append(c[0]-q[0])
    d=np.array(d);d2=np.array(d2)
    r=dict(nm=nm,new=new/12,trades=len(lg)/12,cagr=e[0],dd=e[1],h1=e[2],h2=e[4],sl=f[0],sldd=f[1],sl1=f[2],sl2=f[4],all_m=al['mean'],PF=al['PF'],add_n=t['n'],add_m=t.get('mean',np.nan),add_PF=t.get('PF',np.nan),add_exT=t.get('exT',np.nan),add_1=t.get('m1',np.nan),add_2=t.get('m2',np.nan),d_med=np.median(d[:,0]),win=(d[:,0]>0).mean()*100,win1=(d[:,1]>0).mean()*100,win2=(d[:,2]>0).mean()*100,dsl=np.median(d2),wsl=(d2>0).mean()*100)
    return r
V=[('今のルール',{},None)]
g=lambda n,k,xs:[(f'{n} {x}',{k:x},None) for x in xs]
V+=g('値幅','vc',[.8,.85,.95,1.,1.05,1.1,9])+g('出来高','vd',[.8,.85,.95,1.,1.05,1.1,1.2,9])+g('当日','chg',[.02,.04,.05,.07,9])+g('前日','prev',[.02,.04,.05,.07,9])
V+=g('UD比','ud',[1.2,1.3,1.5,1.6,1.8,2.,99])+g('安値から','low',[.5,.75,1.25,1.5,2.,-1])+g('売買代金','dv',[97.5,96,94,93,92,90,87.5,85,80,70,50])+g('RS189','rs',[95,92.5,87.5,85,80,70])
V+=g('高値から','hi',[.9,.85,.8,.7,.65,.6])+g('HL位置','pos',[0,.25,.6,.75])+[('SAR外す',dict(sar=False),None),('MA並び外す',dict(ma=False),None),('MA 50・200日線の上だけ',dict(ma='c200'),None)]
q=pd.Series(QC);q50=q.rolling(50).mean().to_numpy();sma=lambda n:q.rolling(n).mean().to_numpy();sp=spy.Close;e21=q.ewm(span=21,adjust=False).mean().to_numpy()
V+=[('地合いなし',{},np.ones(N,bool))]+[(f'地合い 200日線−{k}%まで',{},QC>q200*(1-k/100)) for k in(1,2,3,5)]+[(f'地合い {n}日線',{},QC>sma(n)) for n in(100,150,250)]+[('地合い 200か50日線の上',{},(QC>q200)|(QC>q50)),('地合い 200日線か21EMA上向き',{},REG|((QC>e21)&(e21>np.r_[np.full(5,np.nan),e21[:-5]]))),('地合い SPY200日線',{},(sp>sp.rolling(200).mean()).to_numpy())]
R=[]
for nm,o,rg in V:R.append(row(nm,sig(**o),rg))
D=pd.DataFrame(R).set_index('nm');D.to_pickle('sweep.pkl')
pd.set_option('display.width',300,'display.max_columns',40,'display.max_rows',200)
print(D[['new','trades','cagr','dd','h1','h2','sl','sldd','sl1','sl2','all_m','PF']].round(1).to_string());print(D[['add_n','add_m','add_PF','add_exT','add_1','add_2','d_med','win','win1','win2','dsl','wsl']].round(1).to_string())
