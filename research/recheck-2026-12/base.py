import numpy as np,pandas as pd
exec(open('sim2.py').read())
print('全シグナル',len(sig_all),'採用',len(sig));print('成功度が計算不可の日の割合 2015-',np.isnan(hv[dates>='2015']).mean().round(3))
nanspell=pd.Series(np.isnan(hv),dates)['2015':];g=(nanspell!=nanspell.shift()).cumsum()
print([(str(x.index[0].date()),len(x),'好調' if good[pos_of[x.index[0]]] else '不調') for _,x in nanspell.groupby(g) if x.iloc[0]])
_,_,full=fund('proxy');rule=np.where(full,1.,np.where(good,0.,1.));prod=np.where(full,1.,np.where(np.isnan(hv)|good,0.,1.))
def show(nm,e):print(f"{nm:40s} 全 {stats(e)[0]:6.1%}/{stats(e)[1]:6.1%} | 15-20 {stats(e,'2015','2020')[0]:6.1%}/{stats(e,'2015','2020')[1]:6.1%} | 21-26 {stats(e,'2021','2026')[0]:6.1%}/{stats(e,'2021','2026')[1]:6.1%} | 株{run.stock.mean():.0%} 枠{run.sleeve.mean():.0%}",flush=True)
if __name__=='__main__':
    show('個別株だけ',run(np.zeros(n)))
    show('今のルール（研究の扱い：直前の状態を維持）',run(rule));show('今のルール（サイトの扱い：計算不可は0%）',run(prod))
    show('同・真ん中1本のTQQQルール',run(rule,fundname='center'))
    show('枠だけ（株なし）',run(rule,gate=np.ones(n,bool)));show('常に100%枠',run(np.ones(n)));show('株なし・常に枠100%',run(np.ones(n),gate=np.ones(n,bool)))
