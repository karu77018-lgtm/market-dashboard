import numpy as np, pandas as pd
src = open('exits.py').read().split("# Step 1: diagnostic")[0]
src = src.replace("pct = 0.10 if (variant == 'V1' and len(p['trig']) >= 2) else 0.15",
                  "pct = TIGHT if (variant == 'V1' and len(p['trig']) >= 1) else 0.15")
# live rule: the close-based exits (line / protection) are executed at the next session's open; the -8% stop stays intraday
src = src.replace("            px = o if o <= p['stop'] else p['stop'] if l <= p['stop'] else c if (c < line or (prot is not None and c < prot)) else None",
"""            if p.get('flag'):
                px = o
            else:
                px = o if o <= p['stop'] else p['stop'] if l <= p['stop'] else None
                if px is None and (c < line or (prot is not None and c < prot)):
                    p['flag'] = True""")
exec(src)
fmt = lambda name, r: print(f"{name:34s} 年率 {r[0]:6.1%} DD {r[1]:6.1%} | 2015-20 {r[2]:6.1%} (DD {r[4]:6.1%}) | 2021-26 {r[3]:6.1%} (DD {r[5]:6.1%})", flush=True)
for qm, lab in (('none', '株だけ'), ('switch', '余剰QQQ切替')):
    print(f'\n== {lab}（手仕舞いは翌営業日の寄り）')
    globals().update(TIGHT=0.15); fmt('V0p 今のルール（最高値-15%）', run(sig, 'V0p', qmode=qm))
    for T in (0.10, 0.12):
        globals().update(TIGHT=T); fmt(f'買い増し後は 最高値-{T:.0%}', run(sig, 'V1', qmode=qm))
