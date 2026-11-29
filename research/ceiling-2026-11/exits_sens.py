import numpy as np, pandas as pd
src = open('exits.py').read().split("# Step 1: diagnostic")[0]
src = src.replace("pct = 0.10 if (variant == 'V1' and len(p['trig']) >= 2) else 0.15",
                  "pct = TIGHT if (variant == 'V1' and len(p['trig']) >= NADD) else 0.15")
exec(src)
fmt = lambda name, r: print(f"{name:30s} 年率 {r[0]:6.1%} DD {r[1]:6.1%} | 2015-20 {r[2]:6.1%} (DD {r[4]:6.1%}) | 2021-26 {r[3]:6.1%} (DD {r[5]:6.1%})", flush=True)
for qm, lab in (('none', '株だけ'), ('switch', '余剰QQQ切替')):
    print(f'\n== {lab}')
    for NADD in (2, 1):
        for TIGHT in (0.08, 0.10, 0.12, 0.15):
            globals().update(NADD=NADD, TIGHT=TIGHT)
            fmt(f'{NADD}回買い増し後 最高値-{TIGHT:.0%}', run(sig, 'V1', qmode=qm))
