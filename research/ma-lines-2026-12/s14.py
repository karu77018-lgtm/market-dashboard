from s10 import *
rg=np.random.default_rng(0)
atr=(pd.concat([]) if 0 else None)
pc=c.shift(1);tr=np.maximum(h-l,np.maximum((h-pc).abs(),(l-pc).abs()));atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
em={n:c.ewm(span=n,adjust=False).mean() for n in (5,9,10,21)}
base={'本命':hon,'本命ゆるめ(UD/2倍なし)':sel&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12),'選定のみ(代金5%RS10%TT)':sel,
 '代金20%RS20%で本命型':liq&tt&(rk>=.8)&(dp>=.8)&K['値幅縮小']&K['出来高枯れ']&(ch<.03)&(ch.shift(1)<=.03)&(ext<=.12)&(ud<1.4)&(c>=2*lo)}
def grab(B,X): return np.array([X.at[a,t] for a,t in zip(B.d,B.t)],float)
def line(nm,x,d): 
    e=d<'2020-07'
    print(f'   {nm:<16} n{len(x):4d} 負け{(x<=0).mean():.0%} 損切-8%以下{(x<=-.079).mean():.0%} 平均{x.mean()*100:+.2f} 中央{x.median()*100:+.1f} PF{pf(x):.2f}[{pf(x[e]):.2f}/{pf(x[~e]):.2f}]')
for k,s in base.items():
  B=sim(s);print('\n##',k,len(B),f'負け{(B.r<=0).mean():.0%} PF{pf(B.r):.2f}')
  nx=o.shift(-1)
  for n in (5,9,21):
    dA=grab(B,(c/em[n]-1)/(atr/c)); 
    print(f' 終値と{n}EMA');line('線より下',B.r[dA<0],B.d[dA<0]);line('線より上',B.r[dA>=0],B.d[dA>=0])
    q1=np.quantile(dA,[1/3,2/3])
    for nm,m in((f'近い3分の1(<{q1[0]:.1f}ATR)',dA<=q1[0]),('中',(dA>q1[0])&(dA<=q1[1])),(f'遠い3分の1(>{q1[1]:.1f}ATR)',dA>q1[1])): line(nm,B.r[m],B.d[m])
  dO=grab(B,(nx/em[9]-1)/(atr/c));q1=np.quantile(dO,[1/3,2/3]);print(' 翌朝の寄りと9EMA')
  for nm,m in(('線より下',dO<0),('線より上',dO>=0),(f'遠い3分の1(>{q1[1]:.1f}ATR)',dO>q1[1])): line(nm,B.r[m],B.d[m])
