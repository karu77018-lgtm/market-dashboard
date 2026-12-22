exec(open('hl.py').read())
A=pd.read_pickle('A.pkl');B=A[A.cur].reset_index(drop=True);sd=lambda b:{d:g.sort_values('rs189',ascending=False).ticker.tolist() for d,g in b.groupby('date')}
s1=sd(B[B.qdd<=-.01]);D=draws(60,seed=21)
print('FF金利 直近',ff[-1])
for nm,sh,k in(('A サイト現状(件数不足0%)',prod,{}),('B +状態維持',rule,{}),('C B+QQQ−1%',rule,dict(sigd=s1)),('D C+MMF',rule,dict(sigd=s1,rf=.004)),('E D+上限100%',rule,dict(sigd=s1,rf=.004,stock_cap=1.)),('A 費用込',prod,dict(cost_s=.001,cost_t=.0005)),('D 費用込',rule,dict(sigd=s1,rf=.004,cost_s=.001,cost_t=.0005))):
    l=[];e=go(sh,log=l,**k);line(nm,e)
    x=pd.DataFrame(l);print('   売買',len(x),'勝率',round((x[4]>0).mean()*100),'平均',round(x[4].mean()*100,1),'年別',{d.year:round(v*100) for d,v in (lambda y:(y/y.shift(1).fillna(1)-1))(e.resample('YE').last()).items()})
for nm,k in(('B',{}),('C',dict(sigd=s1)),('D',dict(sigd=s1,rf=.004)),('E',dict(sigd=s1,rf=.004,stock_cap=1.))):
    R=np.array([S(go(fsh(1.-g),**k)) for g in D]);print(nm,'ずらし60通り中央',np.median(R,axis=0).round(1),'DD −30%以内の割合',(R[:,1]>=-30).mean(),'最悪DD',R[:,1].min().round(1))
# 年ごとに1年抜いた差
e1,e0=go(rule,sigd=s1).pct_change().fillna(0),go(rule).pct_change().fillna(0);w=np.log1p(e1)-np.log1p(e0);y=w.groupby(w.index.year).sum();print('C−B 年別(対数%)',(y*100).round(1).to_dict(),'最大の年を除く合計',round((y.sum()-y.max())*100,1))
e1,e0=go(np.zeros(n),sigd=s1).pct_change().fillna(0),go(np.zeros(n)).pct_change().fillna(0);w=np.log1p(e1)-np.log1p(e0);y=w.groupby(w.index.year).sum();print('株だけ',(y*100).round(1).to_dict())
q=C['QQQ'];z=(q/q.rolling(252).max()-1)[(reg)&(dates>='2015')];print('地合いOKの日のうち−1%以内',(z>-.01).mean())
