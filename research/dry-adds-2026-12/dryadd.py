"""買い増しのタイミング比較 (2026-12, local only; never on GitHub Actions)

今のルール: 終値が建値+10% / +20% → 翌始値で同額買い増し。
比べる案 : ブレイク後（建値から一度上げた後）の押しで、出来高が枯れた日 → 翌始値で同額買い増し。

Run in a work dir holding ../scripts-2026-11 (prod3.py, tp_x.py, x2.py) and the pickles built as in
../record-context-2026-11 (close, open, low, volume, honmei, health, tqfund) plus prep_kept.py's sig_ud / fund25.
Everything else (entries, stops, exits, sleeve, caps) is the production engine.

  SIG=sig_ud.pkl FUND=fund25.pkl END=2026-11-13 python3 dryadd.py         # replace / bounce / combined (3)
  SIG=sig_ud.pkl FUND=fund25.pkl END=2026-11-13 V2=1 python3 dryadd.py    # combined grid (12) + no-volume controls
"""
import os, sys, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, '.')
import prod3 as P
tp = P.tp
ORIG_STEP = tp.step
ORIG_ADDS = tp.ADDS

C = P.C
V = pd.read_pickle('volume.pkl').astype('float64').reindex(C.index)
TK = [t for t in P.tick if t in C.columns and t in V.columns]
col = {t: j for j, t in enumerate(TK)}
IDX = {d: i for i, d in enumerate(P.days)}
Cn = C[TK].to_numpy(float)
Vn = V[TK].to_numpy(float)
V50 = V[TK].rolling(50, min_periods=40).mean().to_numpy(float)
VR3 = V[TK].rolling(3).mean().to_numpy(float) / V50            # 3日平均出来高 ÷ 50日平均
MA50 = C[TK].rolling(50).mean().to_numpy(float)                # ≒ 10週線

CFG = {}


def _now(p, c):
    for n, lvl in enumerate(ORIG_ADDS):
        if n not in p['triggered'] and round(c / p['entry'] - 1, 9) >= lvl:
            p['triggered'].append(n)
            p['pending_add'] = int(p.get('pending_add', 0)) + 1
            p['x']['n'] += 1


def _pullback(p, i, j, c, need_dry):
    x = p['x']
    ok = (x['hc'] >= p['entry'] * (1 + CFG['run'])
          and x['hc'] > x['last_hc']
          and c <= x['hc'] * (1 - CFG['pb'])
          and c >= p['entry']
          and (not CFG['ma'] or (not np.isnan(MA50[i, j]) and c >= MA50[i, j])))
    if need_dry:
        ok = ok and not np.isnan(VR3[i, j]) and VR3[i, j] <= CFG['vr']
    return ok


def step(pf, day, prev, q, signal, bars, sleeve=None):
    ORIG_STEP(pf, day, prev, q, signal, bars, sleeve)
    i = IDX[day]; mode = CFG['mode']
    for t, p in pf['positions'].items():
        if p.get('stale') or p.get('pending_exit') or p.get('entry_day') is None:
            continue
        x = p.setdefault('x', {'n': 0, 'hc': p['entry'], 'last_hc': -1.0, 'armed': None})
        c = p['last']
        x['hc'] = max(x['hc'], c)
        if mode == 'now':
            _now(p, c); continue
        if x['n'] >= 2:
            continue
        j = col.get(t)
        if j is None:
            continue
        if mode in ('both', 'bothpb'):
            _now(p, c)
            if x['n'] >= 2:
                continue
        if mode in ('dry', 'pb', 'both', 'bothpb'):
            if _pullback(p, i, j, c, need_dry=(mode not in ('pb', 'bothpb'))):
                p['pending_add'] = int(p.get('pending_add', 0)) + 1
                x['n'] += 1; x['last_hc'] = x['hc']
        elif mode == 'bounce':
            if _pullback(p, i, j, c, need_dry=True):
                x['armed'] = i
            elif (x['armed'] is not None and i - x['armed'] <= CFG['win'] and c >= p['entry']
                  and c > Cn[i - 1, j] and Vn[i, j] > V50[i, j]):
                p['pending_add'] = int(p.get('pending_add', 0)) + 1
                x['n'] += 1; x['last_hc'] = x['hc']; x['armed'] = None
            elif x['armed'] is not None and i - x['armed'] > CFG['win']:
                x['armed'] = None


def cagr(s):
    y = (s.index[-1] - s.index[0]).days / 365.25
    return (s.iloc[-1] / s.iloc[0]) ** (1 / y) - 1


def one(args):
    name, cfg = args
    CFG.clear(); CFG.update(cfg)
    if cfg['mode'] == 'base':
        tp.step = ORIG_STEP; tp.ADDS = ORIG_ADDS
    else:
        tp.step = step; tp.ADDS = ()
    end = os.environ.get('END') or P.days[-1]
    i1 = P.days.index(max(d for d in P.days if d <= end))
    pf, L = P.run(P.days.index('2015-01-02'), i1, log=True)
    e = L['eq'].copy(); e.index = pd.to_datetime(e.index)
    oct_ = P.run(P.days.index('2026-10-05'), i1) if '2026-10-05' in P.days else None
    adds = sum(c['adds'] for c in pf['closed']) + sum(p['adds'] for p in pf['positions'].values())
    yrs = (e.index[-1] - e.index[0]).days / 365.25
    return (name, cagr(e), cagr(e['2015':'2020']), cagr(e['2021':'2026']), (e / e.cummax() - 1).min(),
            (oct_['equity'][-1][1] - 1) if oct_ else float('nan'), adds / yrs)


def variants2():
    v = [('今のルール（+10%/+20%）', dict(mode='now'))]
    for run in (0.05, 0.10):
        for pb in (0.03, 0.05):
            v.append((f'併用・押しのみ（出来高条件なし） 上げ{run:.0%} 押し{pb:.0%}', dict(mode='bothpb', run=run, pb=pb, vr=9, ma=True)))
            for vr in (0.6, 0.75, 0.9):
                v.append((f'併用・枯れ押し 上げ{run:.0%} 押し{pb:.0%} ≤{vr}', dict(mode='both', run=run, pb=pb, vr=vr, ma=True)))
    return v


def variants():
    v = [('元のエンジン（確認用）', dict(mode='base')),
         ('今のルール（+10%/+20%）', dict(mode='now'))]
    for run in (0.05, 0.10):
        for pb in (0.03, 0.05):
            v.append((f'押しのみ・出来高条件なし 上げ{run:.0%} 押し{pb:.0%}',
                      dict(mode='pb', run=run, pb=pb, vr=9, ma=True)))
            for vr in (0.6, 0.75, 0.9):
                v.append((f'枯れ押し 上げ{run:.0%} 押し{pb:.0%} 出来高≤{vr}',
                          dict(mode='dry', run=run, pb=pb, vr=vr, ma=True)))
    for vr in (0.6, 0.75, 0.9):
        v.append((f'枯れ押し→出来高増の反発 上げ5% 押し3% ≤{vr}',
                  dict(mode='bounce', run=0.05, pb=0.03, vr=vr, ma=True, win=10)))
        v.append((f'今のルール＋枯れ押し（合計2回まで） ≤{vr}',
                  dict(mode='both', run=0.05, pb=0.03, vr=vr, ma=True)))
    v.append(('枯れ押し 上げ5% 押し3% ≤0.75 10週線条件なし',
              dict(mode='dry', run=0.05, pb=0.03, vr=0.75, ma=False)))
    return v


if __name__ == '__main__':
    import multiprocessing as mp
    mp.set_start_method('fork')
    w = int(os.environ.get('WORKERS', '4'))
    with ProcessPoolExecutor(w) as ex:
        for r in ex.map(one, variants2() if os.environ.get('V2') else variants()):
            print(f'{r[0]:44s}| 全 {r[1]*100:5.1f}% | 15-20 {r[2]*100:5.1f}% | 21-26 {r[3]*100:5.1f}% '
                  f'| DD {r[4]*100:6.1f}% | 10月再現 {r[5]*100:+6.1f}% | 買い増し 年{r[6]:.0f}回', flush=True)
