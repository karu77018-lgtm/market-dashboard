import pandas as pd,numpy as np,json,warnings;warnings.filterwarnings('ignore')
R='../../'
C=pd.read_pickle('C.pkl');V=pd.read_pickle('V.pkl');spy=pd.read_pickle('spy.pkl');q=pd.read_pickle('qqq.pkl')
C=C.where(C>0)
dv=(C*V).rolling(50,min_periods=40).mean()
liq=(C>=10)&(dv>=20e6)&(C.rolling(252,min_periods=252).count()>=252)
rsl=C.div(spy,axis=0); H=rsl.rolling(252,min_periods=252).max()
off=1-rsl/H; poff=1-C/C.rolling(252,min_periods=252).max()
near=(off<=.03)&liq; nh=(off<=1e-6)&liq; nh5=nh.rolling(5,min_periods=1).max().astype(bool)&liq
r189=(C/C.shift(189)-1).where(liq).rank(axis=1,pct=True)
qoff=1-q/q.rolling(252).max(); q200=q>q.rolling(200).mean()
dates=[x for x in C.index[260::5]]
reg={'QQQ高値-5%以内':qoff<=.05,'QQQ -5~-10%':(qoff>.05)&(qoff<=.10),'QQQ -10%超':qoff>.10,'200日線下':~q200}
if __name__=='__main__':
  n=liq.sum(axis=1)
  print('liquid n',n.resample('YE').mean().round().to_dict())
  sets={'NH5(5日内に更新)':nh5,'近接3%':near,'NH5&株価は-5%以下':nh5&(poff>.05),'NH5&RS189上位20%':nh5&(r189>=.8),
   'RS189上位20%':liq&(r189>=.8),'RS189上位20%でNH5なし':liq&(r189>=.8)&~nh5,'RS189上位20%で近接なし':liq&(r189>=.8)&~near,'RS189中位(50-80)&NH5':nh5&(r189>=.5)&(r189<.8),'株価52週高値-3%内':liq&(poff<=.03)}
  for h in (60,120):
    F=(C.shift(-h)/C-1).where(liq); med=F.median(axis=1); top=F.rank(axis=1,pct=True)>=.9
    print(f'\n== {h}日後: 全体中央値との差の平均(日付平均) / 上位10%に入る率(基準10%) / 前半2014-19,後半2020-')
    for rn,rm in reg.items():
      ds=[x for x in dates if rm.get(x,False) and F.loc[x].notna().sum()>100]
      print('--',rn,'日数',len(ds))
      for sn,S in sets.items():
        a=[];b=[];c=[];y=[]
        for x in ds:
          s=S.loc[x]&F.loc[x].notna()
          if s.sum()<5: continue
          a.append(F.loc[x][s].median()-med[x]);b.append(top.loc[x][s].mean());c.append(s.sum());y.append(x.year)
        if not a: continue
        a=pd.Series(a);y=np.array(y);b=np.array(b)
        yr=a.groupby(y).mean()
        print(f'{sn:<22} n/日{np.mean(c):4.0f} 中央値差{a.mean():+.1%} 前{a[y<2020].mean():+.1%} 後{a[y>=2020].mean():+.1%} 上位10%率{b.mean():.1%} 前{b[y<2020].mean():.1%} 後{b[y>=2020].mean():.1%} 勝ち年{(yr>0).sum()}/{len(yr)}')
