from eng2 import *
assert np.allclose(go2().to_numpy(),go(sig()).to_numpy())
B=base();V=[('今',{})]
# 1 再エントリー
for nm,o in (('UD外す',dict(ud=99)),('UD・出来高外す',dict(ud=99,vd=9)),('値幅・出来高・UD外す',dict(ud=99,vd=9,vc=9)),('出来高外す',dict(vd=9))):
    b2=ord_by(sig(**o))
    for wd in (30,90):V.append((f'再入場 {nm} {wd}日内',dict(by2=b2,win_days=wd)))
# 2 手仕舞い
for at in (.3,.5,.8):
    V+=[(f'+{at:.0%}以降 50日線',dict(slow=E50,slow_at=at,trail2=.25)),(f'+{at:.0%}以降 安値34EMA',dict(slow=E34L,slow_at=at)),(f'+{at:.0%}以降 安値50EMA・保護20%',dict(slow=E50L,slow_at=at,trail2=.2))]
V+=[('2日連続割れで売り',dict(conf=2)),('保護12%',dict(trail=.12)),('保護20%',dict(trail=.2)),('保護30%',dict(trail=.3))]
for d,g in((10,0),(15,0),(20,.05)):V.append((f'{d}日で+{g:.0%}未満なら売る',dict(timestop=(d,g))))
# 3 枠と資金
V+=[('株の上限100%',dict(stock_cap=1.)),('1銘柄上限30%',dict(name_cap=.3)),('1銘柄上限50%',dict(name_cap=.5)),('初回20%',dict(size=.2)),('初回25%',dict(size=.25)),('初回25%・上限100%',dict(size=.25,stock_cap=1.)),('初回12.5%・8枠',dict(size=.125,slots=8)),
    ('新規を買い増しより先',dict(sigfirst=True)),('入替 0%未満',dict(swap=0.)),('入替 +5%未満',dict(swap=.05)),('入替 +10%未満',dict(swap=.10)),('入替+10%・新規優先',dict(swap=.10,sigfirst=True)),('入替+20%・新規優先',dict(swap=.20,sigfirst=True))]
# 4 買い増し
V+=[('買い増しなし',dict(adds=())),('+10%だけ',dict(adds=(.1,))),('+5%,+10%',dict(adds=(.05,.10))),('+7%,+15%',dict(adds=(.07,.15))),('+15%,+30%',dict(adds=(.15,.3))),('+10,20,30%',dict(adds=(.1,.2,.3))),('半分ずつ',dict(addk=.5)),('本命再点灯で追加',dict(sigadd=True)),('本命再点灯だけ',dict(sigadd=True,adds=()))]
# 5 損切り
V+=[(f'損切り{int(x*100)}%',dict(stop=x)) for x in(.05,.06,.07,.09,.10,.12)]+[(f'損切り ADR×{x}',dict(stopadr=x)) for x in(1.,1.5,2.,2.5)]+[('値動きで大きさ調整4%',dict(voltgt=.04)),('値動きで大きさ調整5%',dict(voltgt=.05))]
D=show([row(n,B,**k) for n,k in V]);D.to_pickle('imp1.pkl')
