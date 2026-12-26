from nc import st,nm
from lib import *
E=pd.read_pickle('nc.pkl');sf=(1<<3)|(1<<4)
wk=pd.PeriodIndex(idx,freq='W-FRI').asi8;ch=np.r_[np.where(wk[1:]!=wk[:-1])[0],N-1];W=len(ch)      # 各週の最終日
wn=np.searchsorted(ch,np.arange(N));last=np.where(np.arange(N)==ch[wn],wn,wn-1);last[-1]=wn[-1]     # 確定した週
Cw=pd.DataFrame(C[ch].astype(float)).ffill(limit=2);m=Cw.rolling(30).mean();up=(Cw>m).to_numpy();ri=(m>=m.shift(4)).to_numpy();ok=np.isfinite(m.shift(4).to_numpy())
s2=up&ri&ok
def run_(b):
    o=np.zeros(b.shape,np.int32)
    for i in range(1,len(b)):o[i]=np.where(b[i],o[i-1]+1,0)
    return o
n2=run_(s2);nr=run_(ri&ok)
# 途中で30週線を少し割っても続ける数え方（2週連続で割れたらやり直し）
b2=up|np.vstack([up[:1],up[:-1]]);nt=run_(b2&ri&ok)
fin=np.isfinite(C);hist=np.cumsum(fin,0)
w_=last[E.i];j_=E.j.to_numpy();E['w2']=n2[w_,j_];E['wr']=nr[w_,j_];E['wt']=nt[w_,j_]
E['x200']=(C/Z['m200'])[E.i,E.j]-1;mu=Z['m200']>m200p;E['d200']=run_(mu)[E.i,E.j]
def dd(q):
    q=q.sort_values(['j','i']);k=[];l=(-1,-99)
    for j,i in zip(q.j,q.i):
        t=j!=l[0] or i-l[1]>=10;k.append(t)
        if t:l=(j,i)
    return q[k]
hv=(1<<9)|(1<<10)
S={'本命':E[E.cd==0],'本命＋黄':dd(E[(E.cd&~sf)==0]),'1〜2個不足まで':dd(E[E.n<=2])}
E[['i','j','cd','w2','wr','wt','x200','d200']].to_pickle('sg.pkl')
if __name__=='__main__':
    B={'ステージ2の週数（練習帳と同じ）':('w2',[(0,1,'2でない'),(1,8,'初期1〜7週'),(8,22,'中期8〜21週'),(22,40,'後期22〜39週'),(40,999,'40週以上')]),
       '週数（一時的な割れは続きと数える）':('wt',[(0,1,'2でない'),(1,8,'1〜7'),(8,22,'8〜21'),(22,40,'22〜39'),(40,60,'40〜59'),(60,999,'60以上')]),
       '30週線が上向きになってから（週）':('wr',[(0,8,'〜7'),(8,22,'8〜21'),(22,40,'22〜39'),(40,60,'40〜59'),(60,999,'60以上')]),
       '200日線が上向きになってから（日）':('d200',[(0,40,'〜39'),(40,100,'40〜99'),(100,200,'100〜199'),(200,300,'200〜299'),(300,9999,'300以上')]),
       '200日線からの離れ':('x200',[(0,.3,'〜30%'),(.3,.5,'30〜50%'),(.5,.8,'50〜80%'),(.8,1.2,'80〜120%'),(1.2,99,'120%以上')])}
    for t,(c,bs) in B.items():
        print('\n==',t)
        for sn,q in S.items():
            print(' ',sn)
            for a,b,n in bs:
                z=q[(q[c]>=a)&(q[c]<b)]
                if len(z):print(f'    {n:<10}',st(z))
