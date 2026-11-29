"""After-tax / after-cost view of today's rule (local).
Tax: Japanese taxable account 20.315% on net realised gains, losses carried forward 3 years (with a tax return).
Upper-bound assumption: every year's gain is realised in that year (the rule turns over fast: stock holds are
weeks, the TQQQ sleeve rebalances often).  Costs: 0.10% per side on stock trades (spread / open auction),
0.05% per side on TQQQ trades; turnover counted inside the run."""
import numpy as np, pandas as pd
src = open('sim2.py').read()
src = src.replace("    cash,fu,pos,eq=1.0,0.0,{},[]", "    cash,fu,pos,eq=1.0,0.0,{},[]\n    global TURN_S, TURN_F; TURN_S=[]; TURN_F=[]")
src = src.replace("        idle=cash+fu*fo[i]; fu=idle*pend_share/fo[i]; cash=idle-fu*fo[i]",
                  "        idle=cash+fu*fo[i]; _old=fu; fu=idle*pend_share/fo[i]; cash=idle-fu*fo[i]; TURN_F.append((dates[i],abs(fu-_old)*fo[i]))")
src = src.replace("            spend(amt); o=On[i,j]; stocks+=amt", "            spend(amt); o=On[i,j]; stocks+=amt; TURN_S.append((dates[i],amt))")
src = src.replace("            if j in pos: cash+=pos[j]['sh']*px_open(j); del pos[j]", "            if j in pos: TURN_S.append((dates[i],pos[j]['sh']*px_open(j))); cash+=pos[j]['sh']*px_open(j); del pos[j]")
exec(src)
_, _, full = fund('proxy')
rule = np.where(full, 1.0, np.where(good, 0.0, 1.0))
e = run(rule)
Fd = pd.read_pickle('tqfund.pkl')['proxy']
dw = Fd['w'].diff().abs().reindex(e.index).fillna(0)           # inner TQQQ trades as a share of the sleeve
sleeve_val = run.sleeve * e
ts = pd.DataFrame(TURN_S, columns=['d', 'amt']).set_index('d')['amt'].groupby(level=0).sum().reindex(e.index).fillna(0)
tf = pd.DataFrame(TURN_F, columns=['d', 'amt']).set_index('d')['amt'].groupby(level=0).sum().reindex(e.index).fillna(0)
cost = (ts * 0.0010 + (tf + dw * sleeve_val) * 0.0005) / e.shift(1).fillna(1.0)
e_cost = (e.pct_change().fillna(0) - cost).add(1).cumprod()
def after_tax(eq, rate=0.20315):
    y = eq.resample('YE').last(); y = pd.concat([pd.Series([eq.iloc[0]], index=[eq.index[0]]), y])
    r = y.pct_change().dropna(); w, carry, out = 1.0, [], []
    for yr, ret in r.items():
        gain = w * ret
        if gain < 0:
            carry.append([yr.year, -gain]); w += gain
        else:
            taxable = gain
            for c in carry:
                if yr.year - c[0] <= 3 and taxable > 0:
                    use = min(c[1], taxable); c[1] -= use; taxable -= use
            w += gain - taxable * rate
        out.append((yr.year, w))
    return pd.Series(dict(out))
def cagr(eq): return (eq.iloc[-1] / eq.iloc[0]) ** (365.25 / (eq.index[-1] - eq.index[0]).days) - 1
yrs = (e.index[-1] - e.index[0]).days / 365.25
at = after_tax(e); atc = after_tax(e_cost)
print(f"検証どおり（税・コストなし）  年率 {cagr(e):.1%}  {e.iloc[-1]:.0f}倍")
print(f"売買コストあり               年率 {cagr(e_cost):.1%}  {e_cost.iloc[-1]:.0f}倍   (年平均コスト {cost.sum()/yrs:.2%})")
print(f"税引後（毎年全部利益確定）     年率 {at.iloc[-1]**(1/yrs)-1:.1%}  {at.iloc[-1]:.0f}倍")
print(f"コスト＋税引後               年率 {atc.iloc[-1]**(1/yrs)-1:.1%}  {atc.iloc[-1]:.0f}倍")
print('stock turnover / year (x equity):', round((ts / e.shift(1).fillna(1)).sum() / yrs, 1),
      '| sleeve turnover / year:', round(((tf + dw * sleeve_val) / e.shift(1).fillna(1)).sum() / yrs, 1))
