exec(open('hl.py').read())
Z=pd.read_pickle('scan.pkl');print('360規則 前半の良さと後半の良さの順位相関',Z.p1.corr(Z.p2,method='spearman').round(3),'前半上位1割の後半平均順位',Z[Z.p1>=Z.p1.quantile(.9)].p2.mean().round(3),'後半上位1割の前半',Z[Z.p2>=Z.p2.quantile(.9)].p1.mean().round(3))
A=pd.read_pickle('A.pkl');B=A[A.cur].reset_index(drop=True)
def sd(b):return {d:g.sort_values('rs189',ascending=False).ticker.tolist() for d,g in b.groupby('date')}
D=draws(60,seed=11)
allq=np.where(good,1.,.8)
cand={'基準':dict(b=B),'QQQ高値−1%以内は買わない':dict(b=B[B.qdd<=-.01]),'QQQ高値−2%以内は買わない':dict(b=B[B.qdd<=-.02]),'QQQ200日線+13%超は買わない':dict(b=B[B.qext200<=.13]),
'値幅3.5%以上':dict(b=B[B.adr>=.035]),'値幅4%以上':dict(b=B[B.adr>=.04]),'最大上昇日14%以上':dict(b=B[B.maxday>=.14]),'株の上限100%':dict(b=B,stock_cap=1.),'5枠x1/5':dict(b=B,slots=5,size=.2),'5枠x1/5上限100%':dict(b=B,slots=5,size=.2,stock_cap=1.),
'損切り6%':dict(b=B,stop=.06),'損切り5%':dict(b=B,stop=.05),'買い増し+5/10/20':dict(b=B,adds=(.05,.1,.2)),'利益保護11%(増し後)':dict(b=B,trail2=.11),'QQQ−1%＋値幅3.5%':dict(b=B[(B.qdd<=-.01)&(B.adr>=.035)]),'QQQ13%＋値幅3.5%':dict(b=B[(B.qext200<=.13)&(B.adr>=.035)]),'値幅3.5%＋上限100%':dict(b=B[B.adr>=.035],stock_cap=1.)}
ref=None
for nm,k in cand.items():
    k=dict(k);s=sd(k.pop('b'));R=np.array([S(go(fsh(1.-g),sigd=s,**k)) for g in D])
    e=go(rule,sigd=s,**k);y=e.resample('YE').last();y=(y/y.shift(1).fillna(1)-1)
    e0=go(np.zeros(n),sigd=s,**k);s0=S(e0)
    if ref is None:ref,yr=R,y
    w=R-ref
    print(f"{nm:22s} 中央値 {np.median(R[:,0]):5.1f}/{np.median(R[:,1]):5.1f} 前{np.median(R[:,2]):5.1f} 後{np.median(R[:,4]):5.1f} | 差 {np.median(w[:,0]):+5.1f} 勝ち{(w[:,0]>0).mean():4.0%} 前{np.median(w[:,2]):+5.1f} 後{np.median(w[:,4]):+5.1f} DD{np.median(w[:,1]):+5.1f} | 上回った年 {(y>yr+1e-9).sum()}/{(abs(y-yr)>1e-9).sum()} | 株だけ {s0[0]:.1f}/{s0[1]:.1f}",flush=True)
