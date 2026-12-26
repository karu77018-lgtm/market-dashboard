from sg import *
import nc5,types
rng=np.random.default_rng(2)
def cmpb(q,f,n=4000):
    g=q.assign(e=f(q)).groupby([q.t,q.i//21]).apply(lambda z:pd.Series([z.R[z.e].sum(),z.e.sum(),z.R[~z.e].sum(),(~z.e).sum()])).to_numpy();d=[]
    for _ in range(n):
        s=g[rng.integers(0,len(g),len(g))].sum(0)
        if s[1] and s[3]:d.append(s[0]/s[1]-s[2]/s[3])
    d=np.array(d);return f'差{np.mean(d):+.2f} 95%幅{np.percentile(d,2.5):+.2f}〜{np.percentile(d,97.5):+.2f} 差がプラスの割合{(d>0).mean()*100:.0f}%'
for n,q in S.items():
    q=q[q.w2>0];print(n,'初期(1-7) 対 それ以降',cmpb(q,lambda z:z.w2<8));print(n,'初期+中期(-21) 対 後期',cmpb(q,lambda z:z.w2<22))
    a=q[q.w2<8];print('   初期の内訳: 本当の新規(続き数えでも1-7)',st(a[a.wt<8]),'／再スタート',st(a[a.wt>=8]) if (a.wt>=8).any() else '')
one=E[(E.n==1)];print('1つ不足 初期',st(one[(one.w2>0)&(one.w2<8)]),'｜それ以降',st(one[one.w2>=8]))
