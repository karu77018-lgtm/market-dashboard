"""Today's rule after Japanese tax, taxed on the trades the rule actually closes (local research only).

Run inside the allocation-2026-11 data folder (close/open/low.pkl, honmei_all.pkl, honmei.pkl, tqfund.pkl,
x_TQQQ.csv made by that study's data.py / sig / tq.py), optionally after fx.py (fx_usdjpy.csv):
    python3 /path/to/research/aftertax-2026-12/realized.py
Writes results.md / results.json next to this script.  END=YYYY-MM-DD limits the last session.

Engine: ../allocation-2026-11/sim2.py unchanged; this script only records its fills (exec with logging lines
added, every insertion checked).  The run is homogeneous in money (slot = equity/6, caps are shares of equity), so
the real account = K x the engine account, where K starts at 1 and shrinks by costs and paid tax.  Realised P&L of a
fill = K x engine shares x (net price - moving-average cost per share).  Paying tax / costs scales every holding
by the same factor (= paid from the account without realising anything; simple, as asked).

Costs: stocks 0.10% a side, TQQQ 0.05% a side, inside the cost basis / proceeds (deductible, Japanese rule).
TQQQ sleeve: the sleeve is TQQQ shares + cash; shares held after the open of session i = sleeve units x TQQQ
units per NAV unit (rebuilt from tqfund.pkl exactly as tq.py builds the NAV); the daily change is a TQQQ fill
at that open.
Tax: 20.315% of each calendar year's net realised P&L (stocks + TQQQ together), losses carried 3 years
(oldest first).  Paid at the first session of the next year ('next', main case) or the last session of the year
('same').  Unrealised gains at year end are not taxed.  Last session: value with the tax already owed on this
year's realised P&L, and value if everything were sold at the last close (sell costs + tax).
JPY version (fx_usdjpy.csv): cost and proceeds converted at the fill-day rate, tax in yen, account in yen.
"""
import os, json, copy
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOC = os.path.join(HERE, '..', 'allocation-2026-11')
TAX, CS, CT = 0.20315, 0.0010, 0.0005
REF_END = '2026-11-27'                     # the allocation study's last session (63.7% / -40.1%)

# ---------------------------------------------------------------- engine with fill logging
src = open(os.path.join(ALLOC, 'sim2.py'), encoding='utf-8').read()
ins = [
    ("    cash,fu,pos,eq=1.0,0.0,{},[]",
     "    cash,fu,pos,eq=1.0,0.0,{},[]\n    global EV,FU,CASH; EV=[]; FU=[]; CASH=[]"),
    ("            if j in pos: cash+=pos[j]['sh']*px_open(j); del pos[j]",
     "            if j in pos: EV.append((i,j,-pos[j]['sh'],px_open(j))); cash+=pos[j]['sh']*px_open(j); del pos[j]"),
    ("sell=p['sh']*(1-k); cash+=sell*o;", "sell=p['sh']*(1-k); EV.append((i,j,-sell,o)); cash+=sell*o;"),
    ("            if amt>0: spend(amt); p['sh']+=amt/On[i,j];",
     "            if amt>0: EV.append((i,j,amt/On[i,j],On[i,j])); spend(amt); p['sh']+=amt/On[i,j];"),
    ("            spend(amt); o=On[i,j]; stocks+=amt",
     "            spend(amt); o=On[i,j]; stocks+=amt; EV.append((i,j,amt/o,o))"),
    ("                cash+=p['sh']*px; del pos[j]; continue",
     "                EV.append((i,j,-p['sh'],px)); cash+=p['sh']*px; del pos[j]; continue"),
    ("        idle=cash+fu*fo[i]; fu=idle*pend_share/fo[i]; cash=idle-fu*fo[i]",
     "        idle=cash+fu*fo[i]; fu=idle*pend_share/fo[i]; cash=idle-fu*fo[i]; FU.append(fu)"),
    ("v=cash+fu*fc[i]+sum(p['sh']*p['last'] for p in pos.values()); eq.append(v)",
     "v=cash+fu*fc[i]+sum(p['sh']*p['last'] for p in pos.values()); eq.append(v); CASH.append(cash)"),
]
for a, b in ins:
    assert src.count(a) == 1, 'sim2.py changed, insertion point not found: ' + a
    src = src.replace(a, b)
exec(src)   # C, O, dates, n, pos_of, col, Cn, good, fund, run, stats ...

def cagr(s): return (s.iloc[-1] / s.iloc[0]) ** (365.25 / (s.index[-1] - s.index[0]).days) - 1
def mdd(s): return float((s / s.cummax() - 1).min())

_, _, full = fund('proxy')
rule = np.where(full, 1.0, np.where(good, 0.0, 1.0))
END = os.environ.get('END') or str(dates[-1].date())
out = {'end': END}
ref = run(rule, end=REF_END)
out['check'] = dict(cagr=cagr(ref), mdd=mdd(ref), target='63.7% / -40.1%')
print(f"再現チェック 2015-01-02..{REF_END}: 年率 {cagr(ref):.1%} 最大DD {mdd(ref):.1%} (研究値 63.7% / -40.1%)", flush=True)
e = ref if END == REF_END else run(rule, end=END)
EVs, FUs, CASHs = list(EV), np.array(FU), np.array(CASH)
idx = np.array([pos_of[d] for d in e.index]); ev_at = {}
for t in EVs: ev_at.setdefault(t[0], []).append(t)
N = len(idx)

# ---------------------------------------------------------------- TQQQ units per sleeve NAV unit (as tq.py)
Fd = pd.read_pickle('tqfund.pkl')['proxy']
tq = pd.read_csv('x_TQQQ.csv', parse_dates=['date']).set_index('date')
to_, tc_ = tq.open.reindex(Fd.index).to_numpy(), tq.close.reindex(Fd.index).to_numpy()
w = Fd.w.to_numpy(); UT = np.zeros(len(Fd)); ut, ca = 0.0, 1.0; err = 0.0
for k in range(1, len(Fd)):
    no = ut * to_[k] + ca; wt = w[k - 1] if not np.isnan(w[k - 1]) else 0.0
    ut = wt * no / to_[k]; ca = no * (1 - wt); UT[k] = ut; err = max(err, abs(no / Fd.nav_o.iat[k] - 1))
assert err < 1e-9, f'TQQQ NAV rebuild differs from tqfund.pkl ({err})'
UT, TO, TC = (pd.Series(a, index=Fd.index).reindex(dates).to_numpy() for a in (UT, to_, tc_))
_, FC, _ = fund('proxy')
Cf = C.ffill().to_numpy()

# engine account rebuilt from the logged fills must equal the engine's equity
sh, last, worst = {}, {}, 0.0
for k, i in enumerate(idx):
    for _, j, d, px in ev_at.get(i, []):
        sh[j] = sh.get(j, 0.0) + d; last[j] = px
        if sh[j] <= 1e-12: sh.pop(j)
    for j in sh:
        if not np.isnan(Cn[i, j]): last[j] = Cn[i, j]
    v = CASHs[k] + FUs[k] * FC[i] + sum(s * last[j] for j, s in sh.items())
    worst = max(worst, abs(v / e.iat[k] - 1))
assert worst < 1e-8, f'fill log does not rebuild the equity ({worst})'
print('fill log rebuilds the engine equity: max error', f'{worst:.1e}', '| stock fills', len(EVs), flush=True)

# ---------------------------------------------------------------- FX
fx_ok = os.path.exists('fx_usdjpy.csv')
if fx_ok:
    r = pd.read_csv('fx_usdjpy.csv', parse_dates=['date']).set_index('date')['rate']
    FX = r.reindex(r.index.union(dates)).ffill().bfill().reindex(dates).to_numpy()
ONE = np.ones(n)

# ---------------------------------------------------------------- tax ledger
def settle(carries, year, net):
    """carries: list of [year, amount] (mutated).  Returns tax for `year`."""
    for c in carries:
        if year - c[0] > 3: c[1] = 0.0
    if net < 0:
        carries.append([year, -net]); taxable = 0.0
    else:
        taxable = net
        for c in carries:
            if c[0] < year and taxable > 0:
                use = min(c[1], taxable); c[1] -= use; taxable -= use
    carries[:] = [c for c in carries if c[1] > 1e-15 and year + 1 - c[0] <= 3]
    return TAX * taxable

def ledger(fx, tax=True, pay='next'):
    K = 1.0; sh, avg, last = {}, {}, {}; ts, ta = 0.0, 0.0
    carries, pending = [], 0.0
    yr = {}; Wd = np.zeros(N); e_prev, fx_prev = 1.0, fx[idx[0]]
    W0 = fx[idx[0]]; Wstart = W0; ehist = 1.0 * fx[idx[0]]; hold_open, holds = {}, []
    for k, i in enumerate(idx):
        y = dates[i].year
        R = yr.setdefault(y, dict(start=Wstart, pre_start=ehist, rs=0.0, rt=0.0, tax=0.0, paid=0.0))
        if pending:                                     # last year's tax, paid at this open
            K *= 1 - pending / (K * e_prev * fx_prev); R['paid'] += pending; pending = 0.0
        cost = 0.0
        for _, j, d, px in ev_at.get(i, []):
            p = px * fx[i]; last[j] = px
            if d > 0:
                s0 = sh.get(j, 0.0)
                if s0 == 0: hold_open[j] = dates[i]
                avg[j] = (s0 * avg.get(j, 0.0) + d * p * (1 + CS)) / (s0 + d); sh[j] = s0 + d
            else:
                s = -d; R['rs'] += K * s * (p * (1 - CS) - avg[j]); sh[j] -= s
                if sh[j] <= 1e-12 * max(1.0, s):
                    sh.pop(j); avg.pop(j); holds.append((dates[i] - hold_open.pop(j)).days)
            cost += abs(d) * px * CS
        S = FUs[k] * UT[i] if not np.isnan(UT[i]) else 0.0; d = S - ts
        if d > 1e-15:
            ta = (ts * ta + d * TO[i] * fx[i] * (1 + CT)) / S
        elif d < -1e-15:
            R['rt'] += K * (-d) * (TO[i] * fx[i] * (1 - CT) - ta)
        if abs(d) > 1e-15: cost += abs(d) * TO[i] * CT
        ts = S if S > 1e-15 else 0.0
        K *= 1 - cost / e_prev
        for j in sh:
            if not np.isnan(Cn[i, j]): last[j] = Cn[i, j]
        Wi = K * e.iat[k] * fx[i]
        year_end = k == N - 1 or dates[idx[k + 1]].year != y
        if year_end:
            us = K * sum(s * (last[j] * fx[i] - avg[j]) for j, s in sh.items())
            ut_ = K * ts * (TC[i] * fx[i] - ta)
            ms = K * sum(s * last[j] * fx[i] for j, s in sh.items()); mt = K * ts * TC[i] * fx[i]
            if k == N - 1:                              # final session: owed tax, and the sell-everything value
                c1 = copy.deepcopy(carries); owed = settle(c1, y, R['rs'] + R['rt']) if tax else 0.0
                sellc = K * (sum(s * last[j] for j, s in sh.items()) * CS + ts * TC[i] * CT) * fx[i]
                c2 = copy.deepcopy(carries)
                liq = settle(c2, y, R['rs'] + R['rt'] + us + ut_ - sellc) if tax else 0.0
                R.update(final_hold=Wi - owed, final_sold=Wi - sellc - liq, owed=owed, liq_tax=liq)
            t = settle(carries, y, R['rs'] + R['rt']) if tax else 0.0
            R.update(tax=t, end_pre=Wi, us=us, ut=ut_, ms=ms, mt=mt, carry=sum(c[1] for c in carries))
            if k < N - 1:
                if pay == 'same':
                    K *= 1 - t / Wi; R['paid'] += t; Wi = K * e.iat[k] * fx[i]
                else:
                    pending = t
            R['end'] = Wi; Wstart = Wi; ehist = e.iat[k] * fx[i]; R['pre_end'] = ehist
        Wd[k] = Wi; e_prev, fx_prev = e.iat[k], fx[i]
    s = pd.Series(Wd, index=e.index) / W0
    return s, yr, W0, holds

def bounds(Wc):
    """Wc: cost-only daily account (start 1).  Upper: tax on every year's gain at year end (aftertax.py);
    lower: never realised, one tax at the end."""
    U = Wc.copy(); Ku = 1.0; prev = 1.0; carries = []
    ye = Wc.groupby(Wc.index.year).tail(1).index
    for d in Wc.index:
        if d in ye:
            v = Ku * Wc[d]; t = settle(carries, d.year, v - prev)
            Ku *= (v - t) / v; prev = v - t
        U[d] = Ku * Wc[d]
    yrs = (Wc.index[-1] - Wc.index[0]).days / 365.25
    low_final = 1 + (Wc.iloc[-1] - 1) * (1 - TAX)
    return U, low_final ** (1 / yrs) - 1

cur = {'USD': ONE}
if fx_ok: cur['JPY'] = FX
yrs = (e.index[-1] - e.index[0]).days / 365.25
res = {}
for cn, fx in cur.items():
    pre = pd.Series(e.to_numpy() * fx[idx], index=e.index); pre /= pre.iloc[0]
    Wc, _, _, _ = ledger(fx, tax=False)
    Wn, Yn, W0, holds = ledger(fx, pay='next')
    Ws, Ys, _, _ = ledger(fx, pay='same')
    U, low = bounds(Wc)
    last_y = Yn[max(Yn)]
    g = lambda v: (v / W0) ** (1 / yrs) - 1
    res[cn] = dict(
        pre=(cagr(pre), mdd(pre)), cost=(cagr(Wc), mdd(Wc)),
        next_hold=(g(last_y['final_hold']), mdd(Wn)), next_sold=(g(last_y['final_sold']), mdd(Wn)),
        same_hold=(g(Ys[max(Ys)]['final_hold']), mdd(Ws)), same_sold=(g(Ys[max(Ys)]['final_sold']), mdd(Ws)),
        upper=(cagr(U), mdd(U)), lower=(low, mdd(Wc)),
        years={y: dict(pre=R['pre_end'] / R['pre_start'] - 1, after=R['end'] / R['start'] - 1,
                       real=(R['rs'] + R['rt']) / R['start'], rs=R['rs'] / R['start'], rt=R['rt'] / R['start'],
                       unreal=(R['us'] + R['ut']) / R['end_pre'], us=R['us'] / R['end_pre'], ut=R['ut'] / R['end_pre'],
                       us_m=R['us'] / R['ms'] if R['ms'] else np.nan, ut_m=R['ut'] / R['mt'] if R['mt'] else np.nan,
                       tax=R['tax'] / R['start'], paid=R['paid'] / R['start'], carry=R['carry'] / R['end_pre'])
               for y, R in Yn.items()},
        years_same={y: R['end'] / R['start'] - 1 for y, R in Ys.items()},
        hold_days=dict(median=float(np.median(holds)), mean=float(np.mean(holds)), n=len(holds)),
        final_owed=last_y['owed'] / W0, final_liq=last_y['liq_tax'] / W0)

# ---------------------------------------------------------------- report
P = lambda x: '—' if x is None or (isinstance(x, float) and np.isnan(x)) else f'{x * 100:.1f}%'
L = [f'# 税引後の年率（確定ベース）結果', '',
     f'期間 {e.index[0].date()}〜{e.index[-1].date()}（{yrs:.2f}年）。再現チェック（〜{REF_END}）：'
     f'年率 {P(out["check"]["cagr"])}・最大DD {P(out["check"]["mdd"])}（研究値 63.7%・-40.1%）。', '']
for cn, R in res.items():
    yl = sorted(R['years']); full = [y for y in yl if y != yl[-1] or e.index[-1].month == 12 and e.index[-1].day >= 28]
    after = np.array([R['years'][y]['after'] for y in yl]); after_f = np.array([R['years'][y]['after'] for y in full])
    L += [f'## {cn}建て', '', '### 1. 年率と最大DD', '', '| 前提 | 年率 | 最大DD |', '|---|---|---|']
    for lab, key in (('税引前', 'pre'), ('コスト後', 'cost'),
                     ('税引後・確定ベース（翌年初に納税、最終日は売らない）', 'next_hold'),
                     ('同・最終日に全部売った場合', 'next_sold'),
                     ('税引後・確定ベース（年末に納税、売らない）', 'same_hold'),
                     ('同・最終日に全部売った場合', 'same_sold'),
                     ('毎年全部確定（上限側）', 'upper'), ('最後まで確定しない（下限側）', 'lower')):
        L.append(f'| {lab} | {P(R[key][0])} | {P(R[key][1])} |')
    lo, up, mid = R['lower'][0], R['upper'][0], R['next_hold'][0]
    pos = (lo - mid) / (lo - up) if lo != up else np.nan
    L += ['', f'確定ベースは「確定しない」側から「毎年全部確定」側へ {pos * 100:.0f}% の位置'
              f'（0%=確定しない {P(lo)}、100%=毎年全部確定 {P(up)}）。', '',
          '### 2. 年別（翌年初に納税）', '',
          '確定損益と税は年初資産比、含み益と繰越損失は年末資産比。税はその年の確定益への税（翌年初に支払い）。', '',
          '| 年 | 税引前 | 税引後 | 確定損益 | 年末含み益 | 税 | 繰越損失 |', '|---|---|---|---|---|---|---|']
    for y in yl:
        r = R['years'][y]
        L.append(f"| {y}{'*' if y not in full else ''} | {P(r['pre'])} | {P(r['after'])} | {P(r['real'])} | "
                 f"{P(r['unreal'])} | {P(r['tax'])} | {P(r['carry'])} |")
    L += ['', '*は途中までの年（最終年の税は未払い）。', '', '### 3. 税引後の単年リターン', '',
          f'全{len(yl)}年：中央値 {P(np.median(after))}、平均 {P(after.mean())}。'
          f'途中の年を除く{len(full)}年：中央値 {P(np.median(after_f))}、平均 {P(after_f.mean())}。', '',
          '### 4. 個別株とTQQQ枠の確定タイミング', '',
          '| | 個別株 | TQQQ枠 |', '|---|---|---|',
          f"| 年末の含み益（資産比・平均） | {P(np.mean([R['years'][y]['us'] for y in yl]))} | {P(np.mean([R['years'][y]['ut'] for y in yl]))} |",
          f"| 年末の含み益（その部分の時価比・平均） | {P(np.nanmean([R['years'][y]['us_m'] for y in yl]))} | {P(np.nanmean([R['years'][y]['ut_m'] for y in yl]))} |",
          f"| 年間の確定損益（年初資産比・平均） | {P(np.mean([R['years'][y]['rs'] for y in yl]))} | {P(np.mean([R['years'][y]['rt'] for y in yl]))} |",
          '', f"個別株の保有日数：中央値 {R['hold_days']['median']:.0f}日、平均 {R['hold_days']['mean']:.0f}日（{R['hold_days']['n']}回）。", '',
          '### 5. 600万円から', '', '| 年率 | 10年後 | 12年後 | 47.9%以上か |', '|---|---|---|---|']
    for lab, key in (('確定ベース・売らない', 'next_hold'), ('確定ベース・全部売る', 'next_sold'),
                     ('毎年全部確定', 'upper'), ('確定しない', 'lower')):
        r = R[key][0]
        L.append(f'| {lab} {P(r)} | {600 * (1 + r) ** 10 / 1e4:.2f}億円 | {600 * (1 + r) ** 12 / 1e4:.2f}億円 | '
                 f"{'上回る' if r >= 0.479 else '下回る'} |")
    L += ['', '47.9%なら10年で約3.0億円（600万円×1.479^10）。', '']
txt = '\n'.join(L)
open(os.path.join(HERE, 'results.md'), 'w', encoding='utf-8').write(txt + '\n')
json.dump({'check': out['check'], 'end': END, 'res': res}, open(os.path.join(HERE, 'results.json'), 'w'),
          ensure_ascii=False, indent=1, default=float)
print(txt)
