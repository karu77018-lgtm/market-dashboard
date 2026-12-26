exec(open('c0.py').read())
C0=[('今',{}),('出来高1.0',dict(vd=1.)),('出来高1.1',dict(vd=1.1)),('出来高なし',dict(vd=9)),
('UD1.5',dict(ud=1.5)),('代金94',dict(dv=94)),('代金93',dict(dv=93)),
('出来高1.1+UD1.5',dict(vd=1.1,ud=1.5)),('出来高1.1+UD1.6',dict(vd=1.1,ud=1.6)),('出来高1.1+代金94',dict(vd=1.1,dv=94)),('出来高1.1+代金93',dict(vd=1.1,dv=93)),('出来高1.1+代金92',dict(vd=1.1,dv=92)),
('UD1.6+代金93',dict(ud=1.6,dv=93)),('出来高1.1+UD1.6+代金93',dict(vd=1.1,ud=1.6,dv=93)),('出来高1.2+UD1.5+代金93',dict(vd=1.2,ud=1.5,dv=93)),('出来高1.0+UD1.6+代金94',dict(vd=1.,ud=1.6,dv=94)),
('出来高1.1+前日4%',dict(vd=1.1,prev=.04)),('値幅.85+出来高1.2',dict(vc=.85,vd=1.2)),('全部1段緩める',dict(vc=1.,vd=1.,chg=.04,prev=.04,ud=1.6,low=.75,dv=92.5,rs=87.5))]
R=pd.DataFrame([row(n,sig(**o)) for n,o in C0]).set_index('nm');R.to_pickle('combo.pkl')
pd.set_option('display.width',300,'display.max_columns',40)
print(R[['new','trades','cagr','dd','h1','h2','sl','sldd','add_n','add_m','add_PF','add_exT','add_1','add_2','d_med','win','win1','win2','dsl','wsl']].round(1).to_string())
def gaps(o):
    x=sig(**o)&G;d=np.where(x[i15:].any(1))[0];g=np.diff(d)
    m=pd.Series(x.any(1)[i15:],idx[i15:]);mm=m.groupby(m.index.to_period('M')).any()
    return f"本命が出た日 {len(d)/(N-i15)*100:.0f}% 出ない月 {(~mm).mean()*100:.0f}% 最長 {np.sort(g)[::-1][:4]}営業日 最後 {idx[i15+d[-1]].date()} 年別新規"
for n,o in C0[:3]+C0[8:9]+C0[13:14]:print(n,gaps(o))
# 年ごと
def yearly(s,**k):
    e=go(s,**k);y=e.groupby(e.index.year).last();return (y/y.shift().fillna(1)-1)*100
Y=pd.DataFrame({n:yearly(sig(**o)) for n,o in [C0[0],C0[2],C0[8],C0[10]]});print(Y.round(0).T.to_string())
# 追加分の月ブロックブートストラップ
for n,o in C0[1:]:
    x=sig(**o)&G;x[:i15]=False;a=persig(x&~(b&G));bb=b&G;bb[:i15]=False;z=persig(bb);per=idx[a.i.to_numpy(int)].to_period('M');gr=[g.r.to_numpy() for _,g in a.groupby(per)]
    r=np.random.default_rng(3);bs=[np.concatenate([gr[k] for k in r.integers(0,len(gr),len(gr))]).mean() for _ in range(3000)]
    print(n,'追加分の平均',round(a.r.mean(),1),'5-95%',np.percentile(bs,[5,95]).round(1),'>0',round((np.array(bs)>0).mean()*100))
# 今の本命だけ：10営業日/20/60日の素のリターン（同日の選定銘柄平均との差）
