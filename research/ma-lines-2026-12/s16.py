from s15 import *
# 上場来VWAP: 上場2年以内 / 2年超, 同じ集団の中で上と下を比べる
L=Ls['上場来VWAP'];ag=c.notna().cumsum()
for nm,g in (('上場1〜2年',(ag>252)&(ag<=504)),('上場2〜5年',(ag>504)&(ag<=1260)),('5年超',ag>1260)):
  G2=(liq&g&L.notna()).values;ab=(c>L).values;o_=[]
  for H in(20,60):
    F=(c.shift(-H)/c-1).values;z=[]
    for i in D:
      if i+H<n:
        a=F[i][G2[i]&ab[i]];b=F[i][G2[i]&~ab[i]]
        if len(a)>=5 and len(b)>=5: z.append((idx[i].year,np.nanmean(a)-np.nanmean(b)))
    z=np.array(z);yy=pd.Series(z[:,1]).groupby(z[:,0]).mean();e=z[:,0]<2020
    o_.append(f'{H}日 上-下 {z[:,1].mean()*100:+.2f} [前{z[e,1].mean()*100:+.2f}/後{z[~e,1].mean()*100:+.2f}] 年{(yy>0).sum()}/{len(yy)} 日数{len(z)}')
  print(nm,*o_)
