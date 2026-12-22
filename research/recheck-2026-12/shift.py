exec(open('hl.py').read())
A=pd.read_pickle('A.pkl');B=A[A.cur].reset_index(drop=True)
def sd(b):return {d:g.sort_values('rs189',ascending=False).ticker.tolist() for d,g in b.groupby('date')}
qd=(Q0:=C['QQQ'])/Q0.rolling(252).max()-1;qx=Q0/Q0.rolling(200).mean()-1
bi=B.date.map(pos_of).to_numpy();s=sd(B);b0=S(go(rule));b1=S(go(np.zeros(n)))
rng=np.random.default_rng(5);sh=rng.integers(60,n-60,300)
i15=dates.searchsorted(pd.Timestamp('2014-06-01'))
def day(mask,nm):
    m=np.asarray(mask);f=lambda m:(S(go(rule,sigd=sd(B[m[bi]]))),S(go(np.zeros(n),sigd=sd(B[m[bi]]))))
    a,b=f(m);seg=m[i15:];R=[]
    for k in sh:
        z=m.copy();z[i15:]=np.roll(seg,k%len(seg))
        if abs(z[bi].mean()-m[bi].mean())<.12:R.append(f(z))
    P=np.array([r[0] for r in R]);U=np.array([r[1] for r in R])
    print(f"{nm:20s} 残{m[bi].mean():.0%} 全体{a[0]:.1f}/{a[1]:.1f} 前{a[2]:.1f} 後{a[4]:.1f} 株だけ{b[0]:.1f}/{b[1]:.1f} 前{b[2]:.1f} 後{b[4]:.1f} | 時期をずらした偽物{len(R)}通りの中央{np.median(P[:,0]):.1f} 株だけ{np.median(U[:,0]):.1f} 上回る割合 全体{(P[:,0]<a[0]).mean():.0%} 前{(P[:,2]<a[2]).mean():.0%} 後{(P[:,4]<a[4]).mean():.0%} 株{(U[:,0]<b[0]).mean():.0%}",flush=True)
print('基準',np.round(b0,1),np.round(b1,1))
for x in(-.0025,-.005,-.0075,-.01,-.015,-.02,-.025,-.03,-.04):day(qd<=x,f'QQQ高値から{x:.2%}以下')
for w in(20,63,126):
    z=Q0/Q0.rolling(w).max()-1;[day(z<=x,f'{w}日高値から{x:.1%}以下') for x in(-.01,-.02)]
for x in(.10,.12,.13,.14,.16):day(qx<=x,f'200日線+{x:.0%}以下')
print('--- 10/5開始の再現 (2026-10-05〜12-21)')
for nm,k in {'基準':{}, 'QQQ−1%':dict(sigd=sd(B[B.qdd<=-.01])),'QQQ−2%':dict(sigd=sd(B[B.qdd<=-.02])),'200日+13%':dict(sigd=sd(B[B.qext200<=.13])),'上限100%':dict(stock_cap=1.),'値幅3.5%':dict(sigd=sd(B[B.adr>=.035])),'株なし':dict(gate=np.ones(n,bool))}.items():
    l=[];e=go(rule,start='2026-10-05',log=l,**k);print(nm,round((e.iloc[-1]-1)*100,1),round((e/e.cummax()-1).min()*100,1),len(l))
