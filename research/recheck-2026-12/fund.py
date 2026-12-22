import sys;sys.path.insert(0,'/home/claude/karu77018-lgtm/market-dashboard/scripts')
import pandas as pd,numpy as np,tqqq_rule as T,bottom_alert,pickle
T.RAMP_FROM='2000-01-01'
d=pd.read_pickle('../idx.pkl')
def rd(n):
    s=pd.read_csv(f'../{n}.csv');s.columns=['d','v'];s['v']=pd.to_numeric(s.v,errors='coerce');s=s.dropna();return pd.Series(s.v.values,index=pd.to_datetime(s.d))
hy,baa=rd('BAMLH0A0HYM2'),rd('BAA10Y')
proxy=pd.concat([baa[:hy.index[0]-pd.Timedelta(days=1)]*(hy.iloc[0]/baa.asof(hy.index[0])),hy])
_o=bottom_alert.big_flags;VH=d['High']['^VIX'].dropna()
bottom_alert.big_flags=lambda vh,ix:_o(VH,ix)
def synth():
    """TQQQ 1999-: 実物の前は QQQ配当込み×3−経費"""
    q=d['Adj Close']['QQQ'].dropna();qo=d['Open']['QQQ']*d['Adj Close']['QQQ']/d['Close']['QQQ'];r=q.pct_change()
    ff=rd('DFF').reindex(q.index,method='ffill')/100
    c=d['Adj Close']['TQQQ'].reindex(q.index);o=(d['Open']['TQQQ']*d['Adj Close']['TQQQ']/d['Close']['TQQQ']).reindex(q.index)
    lr=3*r-(2*(ff+0.003)+0.0095)/252
    s=c.first_valid_index();i=q.index.get_loc(s);cc=c.to_numpy().copy();oo=o.to_numpy().copy();Q=q.to_numpy();QO=qo.reindex(q.index).to_numpy()
    for k in range(i,0,-1): cc[k-1]=cc[k]/(1+lr.iloc[k])
    for k in range(1,i+1): oo[k]=cc[k-1]*(1+3*(QO[k]/Q[k-1]-1))
    oo[0]=cc[0];return pd.Series(oo,q.index),pd.Series(cc,q.index)
def frame(h=proxy,start='1999-03-10'):
    to,tc=synth();ix=d['Close']['QQQ'].dropna().index;ix=ix[ix>=start];k=d['Adj Close']['QQQ']/d['Close']['QQQ']
    f=pd.DataFrame({'qo':d['Open']['QQQ']*k,'qh':d['High']['QQQ']*k,'ql':d['Low']['QQQ']*k,'qc':d['Adj Close']['QQQ'],'qv':d['Volume']['QQQ'],'to':to,'tc':tc,'vix':d['Close']['^VIX'],'vixh':d['High']['^VIX']}).reindex(ix)
    f[['vix','vixh']]=f[['vix','vixh']].ffill();f['hy']=T.known_before(h,ix);f['gold']=np.nan;return f
def nav(w,f):
    to,tc=f.to.to_numpy(),f.tc.to_numpy();n=len(f);a=np.ones(n);b=np.ones(n);ut=0.;cash=1.;w=np.nan_to_num(np.asarray(w,float))
    for i in range(1,n):
        no=ut*to[i]+cash;ut=w[i-1]*no/to[i];cash=no*(1-w[i-1]);a[i]=no;b[i]=ut*tc[i]+cash
    return a,b
def st(e,a=None,b=None):
    e=e[a:b];y=(e.index[-1]-e.index[0]).days/365.25;return f"{((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100:5.1f}%/{(e/e.cummax()-1).min()*100:5.1f}%"
P=[('2000-03-24','2009-12-31'),('2010-01-01','2017-12-31'),('2018-01-01','2026-12-21'),('2000-03-24','2026-12-21'),('2015-01-02','2026-12-21')]
if __name__=='__main__':
    f=frame();out,_=T.compute_frame(f);avg,tg,_=T.ensemble_frame(f)
    F=pd.DataFrame({'center':out['target'],'full':out['full'],'avg':avg,'ens':tg,'trend':out['trend'],'emerg':out['md_switch'],'hy_wide':out['hy_wide']},index=f.index)
    res={}
    for k in('center','ens','avg'):
        a,b=nav(F[k],f);res[k]=pd.DataFrame({'w':F[k],'full':F.full,'nav_o':a,'nav_c':b},index=f.index);print(k,[st(res[k].nav_c,*p) for p in P])
    a,b=nav(np.ones(len(f)),f);print('TQQQ',[st(pd.Series(b,f.index),*p) for p in P])
    pickle.dump((f,F),open('F.pkl','wb'));res['proxy']=res['ens'];pd.to_pickle(res,'tqfund.pkl')
