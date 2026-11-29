import numpy as np, pandas as pd
exec(open('overlay.py').read().split("show('今のルール', run(rule))")[0])
print('base', end=' '); show('今のルール', run(rule))
for lag in (5, 8):
    nf = fred('nfci.csv', lag)
    for wk in (3, 4, 6):
        for th in (0.03, 0.05, 0.08):
            flag = (nf - nf.shift(5 * wk) >= th).reindex(cal).fillna(False)
            m = flag.reindex(dates).fillna(False).to_numpy(bool)
            fa = fund_capped(flag)
            show(f'NFCI {wk}週+{th:.2f}（公表まで{lag}日）O3', run(rule, fundarr=fa, gate=m, trim=np.where(m, 0.40, np.nan)))
