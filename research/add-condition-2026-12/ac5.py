src=open('ac.py').read();exec(src[:src.index("if __name__=='__main__':")])
vc=Z['vc'];ok=np.isfinite(C);A9=fu((vc<=.9)&ok);NO=np.zeros((K,N),np.uint8)
for sn in('本命','本命+黄'):
    q=S[sn];I,J=q.i.to_numpy(),q.j.to_numpy();print('X##',sn)
    R0,A0,k0,d0=go(I,J,NO,NO)
    def oneadd(p,x):  # xの1回だけ足した時の足した分
        R,A,k,d=go(I,J,p,NO,x1=x);h=k>0;return A[h],yy[q.i][h]
    for x in(.1,.15,.2,.25,.3,.4):
        for n,b in(('全部',ok),('0.9以下',(vc<=.9)&ok),('0.9超',(vc>.9)&ok)):
            a,y=oneadd(fu(b),x);print(f'X  +{x*100:.0f}%で1口 {n:<6} {len(a):3d}件 平均{a.mean():+.2f} 前{a[y<=2020].mean():+.2f} 後{a[y>2020].mean():+.2f} プラス{(a>0).mean()*100:.0f}% 3抜き{np.sort(a)[:-3].mean():+.2f}')
    print('X -- 組み合わせ')
    for n,o in {'今(両方 条件なし)':dict(p1=ALL),'両方0.9以下':dict(p1=A9),'10だけ0.9以下・20なし':dict(p1=A9,p2=NO),'10は0.9以下・20は条件なし':dict(p1=A9,p2=ALL),'10条件なし・20は0.9以下':dict(p1=ALL,p2=A9),'両方0.9以下 20は半分':dict(p1=A9,s2=.5),'10と30 両方0.9以下':dict(p1=A9,x2=.3),'10と15 両方0.9以下':dict(p1=A9,x2=.15),'10と25 両方0.9以下':dict(p1=A9,x2=.25)}.items():
        g=go(I,J,**o);print(f'X  {n:<18}',sh(q,g),f'-2R以下{(g[0]<=-2).mean()*100:.1f}% 最悪{np.nanmin(g[0]):.1f}')
