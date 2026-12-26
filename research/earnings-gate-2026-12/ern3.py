from ern2 import *
tk=[t for t in D if t in TI];EV={t:ev(t) for t in tk}
Y=E[E.t.isin(tk)&(E.n<=2)].drop_duplicates(['i','j']);print('買い場面',len(Y))
rows=[]
for i,j,t,cd in zip(Y.i,Y.j,Y.t,Y.cd):
    n=[b for a,b,h in EV[t] if b>i]
    if not n or n[0]-i>30 or i+1>=len(idn):continue
    b=n[0];d=b-i;bu=O[i+1,j]
    if d==1:continue   # 翌朝の寄りがもう決算後
    lowest=np.nanmin(L[i+1:b,j])/bu-1;alive=lowest>-.08
    rows.append((d,cd,alive,C[b-1,j]/bu-1,O[b,j]/bu-1,C[b,j]/bu-1,O[b,j]/C[b-1,j]-1,idn[i].year))
q=pd.DataFrame(rows,columns=['d','cd','al','cu','op','cl','gap','y']).dropna()
for n,z in(('すべて(2つまで不足)',q),('本命+黄',q[(q.cd&~24)==0])):
    print('##',n)
    for a,b in((2,3),(4,5),(6,7),(8,10),(11,15),(16,20),(21,30)):
        w=z[(z.d>=a)&(z.d<=b)];v=w[w.al];print(f'{a:2d}-{b}日前 {len(w):4d}件 決算まで残る{w.al.mean()*100:3.0f}% 含み益の中央値{v.cu.median()*100:+.1f}% +8%以上の余裕{(v.cu>=.08).mean()*100:3.0f}% 寄りで−8%以下{(v.op<=-.08).mean()*100:4.1f}% −12%以下{(v.op<=-.12).mean()*100:4.1f}% −16%以下{(v.op<=-.16).mean()*100:4.1f}% / 全体に対し−12%以下{((w.op<=-.12)&w.al).mean()*100:4.1f}%')
g=q.gap;print('決算の窓 |中央値|',round(g.abs().median()*100,1),'−8%以下',round((g<=-.08).mean()*100,1),'+8%以上',round((g>=.08).mean()*100,1))
