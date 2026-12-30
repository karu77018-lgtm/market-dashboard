from factors import *
B=base&tt; M=B&(dvp>=95)&(rs189>=90); M2=B&(dvp>=80)&(rs189>=80)
near=(d21>=-.01)&(d21<=.05)
print('== 主役株の重ね')
for n,f in {'主役':M,'主役+RS線3%':M&(gap>=-.03),'主役+更新20':M&up20,'主役+縮小':M&(vc<=.9),'主役+RS線3%+縮小':M&(gap>=-.03)&(vc<=.9),'主役+更新20+縮小':M&up20&(vc<=.9),'主役+更新20+縮小+SAR':M&up20&(vc<=.9)&sar,'主役+更新20+縮小+SAR+売り抜け3':M&up20&(vc<=.9)&sar&(dist<=3),
 '主役+縮小+売り抜け3':M&(vc<=.9)&(dist<=3),'主役+縮小+売り抜け3+SAR':M&(vc<=.9)&(dist<=3)&sar,'主役+RS線3%+売り抜け3':M&(gap>=-.03)&(dist<=3),'主役+RS線3%+縮小+売り抜け3':M&(gap>=-.03)&(vc<=.9)&(dist<=3),'主役+RS線3%+売り抜け3+SAR+QQQ21':M&(gap>=-.03)&(dist<=3)&sar&G(g21),'主役+縮小+21EMA近':M&(vc<=.9)&near,'主役+縮小+21EMA近+売り抜け3':M&(vc<=.9)&near&(dist<=3),'要望+主役+売り抜け3':M&up20&sar&(vc<=.9)&near&(dist<=3),'本命風(縮小+枯れ+UD+2倍)':M&(vc<=.9)&(vd<=.9)&(ch<.03)&(ch.shift(1)<=.03)&(ud<1.4)&(C>=2*lo)}.items(): line(n,f)
print('== 準主役(代金上位20%×RS189上位20%)')
for n,f in {'準主役':M2,'要望+準主役':M2&up20&sar&(vc<=.9)&near,'要望+準主役+売り抜け3':M2&up20&sar&(vc<=.9)&near&(dist<=3),'要望+準主役+安値2倍':M2&up20&sar&(vc<=.9)&near&(C>=2*lo),'準主役+RS線3%+縮小+売り抜け3':M2&(gap>=-.03)&(vc<=.9)&(dist<=3),'準主役+RS線3%+縮小+ADR':M2&(gap>=-.03)&(vc<=.9)&(adr>=.035)&(adr<=.08)}.items(): line(n,f)
j30=(R((C/C.shift(20)-1>=.3).astype(float),10,1).max()>0)
r42=rk(C/C.shift(42)-1)
sq=base&j30&(r42>=90)&(dvp>=80)&(vc<=.9)&(vd<=.9)&(ch<.03)&(ch.shift(1)<=.03)&(C>s50)&(C>s200)&sar&(ud<1.4)
line('急騰→静けさ',sq);line('急騰→静けさ+RS線3%',sq&(gap>=-.03))
print('== 地合い停止中');line('要望の芯',liq&~G(gate)&tt&sar&up20&(vc<=.9)&near);line('主役+RS線3%',liq&~G(gate)&tt&(dvp>=95)&(rs189>=90)&(gap>=-.03))
print('== 手数料なし');
for n,f in {'TT':B,'要望':B&up20&sar&(vc<=.9)&near,'主役':M}.items():
    i,j,r=st(f,0);print(n,round(pf(r),2),round(r.mean()*100,2))
print('== 翌朝の寄りの飛び幅（シグナル日終値比）')
o1=(O.shift(-1)/C-1).to_numpy()
for n,f in {'TT':B,'要望の芯':B&up20&sar&(vc<=.9)&near,'主役':M,'主役+縮小':M&(vc<=.9)}.items():
    i,j,r=st(f);g_=o1[i,j]
    for a,b,t in((-1,-.01,'-1%未満'),(-.01,.01,'±1%'),(.01,.03,'+1〜3%'),(.03,9,'+3%超')):
        k=(g_>a)&(g_<=b);print(f'{n} {t} {k.sum()}件 勝率{(r[k]>0).mean()*100:.0f}% 平均{r[k].mean()*100:+.2f}% PF{pf(r[k]):.2f} 前{pf(r[k&(yr[i]<=2020)]):.2f} 後{pf(r[k&(yr[i]>2020)]):.2f}')
print('== 10ドル条件なし（分割で外れる銘柄の影響）')
lq=(dv>=20e6)&s200.shift(20).notna()&G(gate)&tt;rk2=lambda x:x.where((dv>=20e6)&s200.shift(20).notna()).rank(axis=1,pct=True)*100
m3=lq&(rk2(dv)>=95)&(rk2(C/C.shift(189)-1)>=90)
for n,f in {'主役':m3,'主役+RS線3%':m3&(gap>=-.03),'主役+RS線3%+売り抜け3':m3&(gap>=-.03)&(dist<=3),'主役+縮小+売り抜け3':m3&(vc<=.9)&(dist<=3),'主役+縮小+21EMA近':m3&(vc<=.9)&near,'要望+主役':m3&up20&sar&(vc<=.9)&near,'主役+売り抜け4以上':m3&(dist>=4)}.items(): line(n,f)
l=C.index[-1];q=lambda m:[t for t in cols if m[t].iloc[-1]]
print('今日',{'要望':q(liq&tt&sar&up20&(vc<=.9)&near),'主役':q(liq&tt&(dvp>=95)&(rs189>=90)),'主役+RS線3%':q(liq&tt&(dvp>=95)&(rs189>=90)&(gap>=-.03))})
