import numpy as np,pandas as pd
Z=np.load('/home/claude/bt/panel.npz');Z={k:Z[k] for k in Z.files};idx,T,qq,spy=pd.read_pickle('/home/claude/bt/meta.pkl')
O,H,L,C=Z['O'],Z['H'],Z['L'],Z['C'];N,K=C.shape;yr=idx.year.to_numpy()
QC=qq.Close.to_numpy();QO=qq.Open.to_numpy();q200=pd.Series(QC).rolling(200).mean().to_numpy();REG=QC>q200
m200p=np.vstack([np.full((20,K),np.nan),Z['m200'][:-20]])
BASE=dict(vc=.9,vd=.9,chg=.03,prev=.03,ud=1.4,low=1.0,dv=95,rs=90,hi=.75,pos=.5,sar=True,ma=True)
def parts(**o):
    p={**BASE,**o}
    with np.errstate(invalid='ignore'):
        m={'liq':Z['liq'].astype(bool)}
        ma=(C>Z['m50'])&(Z['m50']>Z['m150'])&(Z['m150']>Z['m200'])&(Z['m200']>m200p)
        if p['ma']=='c200':ma=(C>Z['m50'])&(C>Z['m200'])
        if p['ma']:m['ma']=ma
        m['hi']=C>=p['hi']*Z['hi']
        m['dv']=Z['dvp']>=p['dv'];m['rs']=Z['rsp']>=p['rs']
        m['vc']=Z['vc']<=p['vc'];m['vd']=Z['vd']<=p['vd'];m['chg']=Z['chg']<np.float32(p['chg']);m['prev']=Z['prev']<=np.float32(p['prev'])
        m['ud']=~(Z['ud']>=p['ud']);m['low']=~(C/Z['lo']-1<p['low'])
        if p['sar']:m['sar']=Z['sar']>=0
        m['hl']=~(Z['pos']<p['pos'])
    return m
def sig(**o):
    s=None
    for x in parts(**o).values():s=x if s is None else s&x
    s=s.copy();s[:np.searchsorted(idx,pd.Timestamp('2014-06-01'))]=False;return s
