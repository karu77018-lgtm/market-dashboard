import numpy as np, pandas as pd
exec(open('sim2.py').read())
_, _, full = fund('proxy')
def show(nm, e):
    a, b = stats(e, '2015', '2020'), stats(e, '2021', '2026')
    dd1 = (e['2015':'2020'] / e['2015':'2020'].cummax() - 1).min(); dd2 = (e['2021':'2026'] / e['2021':'2026'].cummax() - 1).min()
    print(f"{nm:34s} 年率 {stats(e)[0]:6.1%} DD {stats(e)[1]:6.1%} | 2015-20 {a[0]:6.1%} (DD {dd1:6.1%}) | 2021-26 {b[0]:6.1%} (DD {dd2:6.1%})", flush=True)
for g_, b_ in ((0, 1), (0.25, 1), (0.5, 1), (1, 1), (0, 0.75), (0, 0.5), (0.5, 0.5)):
    sh = np.where(full, 1.0, np.where(good, g_, b_))
    show(f'好調 {g_:.0%} / 不調 {b_:.0%}' + ('（今のルール）' if (g_, b_) == (0, 1) else ''), run(sh))
for cap in (0.6, 1.0):
    show(f'個別株の上限 {cap:.0%}（好調0/不調100）', run(np.where(full, 1.0, np.where(good, 0, 1.0)), stock_cap=cap))
