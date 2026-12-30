from factors import *
B=base&tt;M=B&(dvp>=95)&(rs189>=90);r42=rk(C/C.shift(42)-1)
j30=R((C/C.shift(20)-1>=.3).astype(float),10,1).max()>0
P={'main':M&up20&sar&(vc<=.9)&(dist<=3),'surge':base&j30&(r42>=90)&(dvp>=80)&sar&(vc<=.9)&(vd<=.9)&(C>s50)&(C>s200)&(ud<1.4)&(ch<.03),'line':M&(gap>=-.03)&(dist<=3),'pull':B&up20&sar&(vc<=.9)&(d21>=-.01)&(d21<=.05),'pullmain':M&up20&sar&(vc<=.9)&(d21>=-.01)&(d21<=.05)&(dist<=3)}
for n,s in P.items():
    line(n,s);i,j,r=st(s);y=pd.Series(r).groupby(yr[i]).agg(['size','sum']);print('   年別+',(y['sum']>0).sum(),'/',len(y),'年平均件数',round(len(r)/13,1),'平均',round(r.mean()*100,2),'2022-',round(pf(r[yr[i]>=2022]),2))
    rng=np.random.default_rng(1);mo=C.index[i].to_period('Q').asi8;u=np.unique(mo);g=[r[mo==z] for z in u];b=[np.concatenate([g[k] for k in rng.integers(0,len(u),len(u))]).mean()*100 for _ in range(1000)];print('   平均の90%区間',np.percentile(b,[5,95]).round(2))
print('TT中SAR上昇の割合',float((B&sar).sum().sum()/B.sum().sum()))
