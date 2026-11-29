import numpy as np, pandas as pd
exec(open('sim2.py').read())
_,_,full=fund('proxy')
rule=np.where(full,1.0,np.where(good,0.0,1.0))
for nm,sh in (('個別株だけ',np.zeros(n)),('今のルール（不調100%/好調0%）',rule)):
    e=run(sh)
    print(f"{nm:26s} 年率 {stats(e)[0]:.1%} DD {stats(e)[1]:.1%} | 2015-20 {stats(e,'2015','2020')[0]:.1%} | 2021-26 {stats(e,'2021','2026')[0]:.1%} | 株 {run.stock.mean():.0%} 枠 {run.sleeve.mean():.0%}")
