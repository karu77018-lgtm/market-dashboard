exec(open("dd6.py").read().split(";R=[]")[0])
R=[]
for x in(0,.015,.02,.025,.03,.035,.04,.05):
    for cap in(.8,1.):
        m=hm(x,.75) if x else FM(np.ones(len(Lx)));e=acct(W0*m,stock_cap=cap);b=pd.Series(nav(W0*m)[1],index=Lx);o=st(b[A00:B00]);R.append((f'高値{x:.1%}内75% 株{cap:.0%}',*q(e),*o))
print(pd.DataFrame(R,columns=['nm','年率','DD','DD5','前','後','2000-14枠だけ年率','同DD']).set_index('nm').round(1).to_string())
def q2(e):y=(e.index[-1]-e.index[0]).days/365.25;return (e.iloc[-1]**(1/y)-1)*100 if y>1 else (e.iloc[-1]-1)*100,(e/e.cummax()-1).min()*100
C2={'今':(FM(np.ones(len(Lx))),.8),'枠75%':(hm(.03,.75),.8),'枠75%+株100%':(hm(.03,.75),1.),'株100%':(FM(np.ones(len(Lx))),1.)}
s0=[f'{y}-{m}-02' for y in range(2015,2026) for m in('01','04','07','10')];a=np.array([[q2(acct(W0*m,stock_cap=c,start=s_)) for m,c in C2.values()] for s_ in s0])
print('開始44通り',{k:dict(年率上=int((a[:,i,0]>a[:,0,0]).sum()),DD浅い同等=int((a[:,i,1]>=a[:,0,1]-.01).sum()),年率差=round(float(np.median(a[:,i,0]-a[:,0,0])),1),DD差=round(float(np.median(a[:,i,1]-a[:,0,1])),1)) for i,k in enumerate(C2)})
m=(hm(.03,.75)[pos_]<1)&(SHARE>0)&(W0[pos_]>0);i=idx>='2015';print('切替回数/年',round((np.diff(m[i].astype(int))!=0).sum()/12,1),'該当日の割合',m[i].mean().round(2))
# 3年ごと・10年後の倍率、最悪の1年
for k,(mm,c) in C2.items():
    e=acct(W0*mm,stock_cap=c);r1=(e/e.shift(252)-1).min()*100;print(k,'倍率',round(e.iloc[-1]),'最悪の252日',round(r1,1),'−30%より深い日数',int((e/e.cummax()-1<-.3).sum()),'−20%より深い',int((e/e.cummax()-1<-.2).sum()))
print('今のQQQ',round(dist[-1]*100,1),'枠の目標',W0[-1],'枠比率',SHARE[-1])
