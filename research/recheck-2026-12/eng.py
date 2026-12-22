exec(open('base.py').read().replace("__name__=='__main__'","False"))
import copy
HI=pd.read_pickle('high.pkl').astype('float64');Hn=HI.to_numpy()
ff=pd.read_csv('../DFF.csv');ff=pd.Series(pd.to_numeric(ff.iloc[:,1]).values,index=pd.to_datetime(ff.iloc[:,0])).reindex(dates,method='ffill').ffill().to_numpy()/100
QC,QO=Cn[:,col['QQQ']],On[:,col['QQQ']]
def go(share,sigd=None,start='2015-01-02',end='2026-12-21',fa=None,size=1/6,slots=6,stock_cap=.8,name_cap=.4,trail=.15,trail2=None,stop=.08,adds=(.10,.20),addk=1.0,el=None,gate=None,rf=0.,cost_s=0.,cost_t=0.,log=None):
    """size: 数値か日別配列。trail2: 1回目の買い増し後の利益保護幅。rf: 現金に付く利息(DFF−差)"""
    fo,fc,_=fa if fa is not None else fund('proxy');sigd=by_day if sigd is None else sigd;E_=En if el is None else el
    sz=np.full(n,size) if np.isscalar(size) else size;st_=np.full(n,stop) if np.isscalar(stop) else stop
    i0=dates.searchsorted(pd.Timestamp(start));i1=dates.searchsorted(pd.Timestamp(end),side='right')
    cash,fu,pos=1.,0.,{};px_=set();pb=[];pa=[];ps=0.;eq=[];wt=getattr(go,'w',None)
    for i in range(i0,i1):
        if rf is not None and rf is not False and rf!=0. and i>i0:
            idle_f=(1-WT[i-1])*fu*fc[i-1] if WT is not None else 0
            cash+=(cash+idle_f)*max(ff[i-1]-rf,0)*(dates[i]-dates[i-1]).days/365
        op=lambda j:(On[i,j] if On[i,j]==On[i,j] else pos[j]['last'])
        for j in list(px_):
            if j in pos:
                p=pos[j];v=p['sh']*op(j);cash+=v*(1-cost_s)
                if log is not None:log.append((dates[p['d']],p['t'],dates[i],op(j)/p['entry']-1,v/p['inv']-1,'exit'))
                del pos[j]
        px_=set();stocks=sum(p['sh']*op(j) for j,p in pos.items());equity=cash+fu*fo[i]+stocks
        def spend(a):
            nonlocal cash,fu
            t=min(cash,a);cash-=t;fu-=(a-t)/fo[i]
        for j,a0 in pa:
            if j not in pos or On[i,j]!=On[i,j]:continue
            p=pos[j];a=min(a0,max(0.,min(name_cap*equity-p['sh']*On[i,j],stock_cap*equity-stocks)),cash+fu*fo[i])
            if a>0:spend(a);p['sh']+=a*(1-cost_s)/On[i,j];p['inv']+=a;stocks+=a
        pa=[]
        for t in pb:
            j=col[t]
            if j in pos or On[i,j]!=On[i,j]:continue
            if len(pos)>=slots:break
            u=equity*sz[i-1];a=min(u,cash+fu*fo[i],max(0.,stock_cap*equity-stocks))
            if a<=u*.25:continue
            spend(a);o=On[i,j];stocks+=a;pos[j]=dict(t=t,d=i,entry=o,stop=o*(1-st_[i-1]),sh=a*(1-cost_s)/o,inv=a,unit=u,trig=[],last=o,hi=o)
        pb=[]
        idle=cash+fu*fo[i];nf=idle*ps/fo[i]
        if cost_t: idle-=abs(nf-fu)*fo[i]*cost_t;nf=idle*ps/fo[i]
        fu=nf;cash=idle-fu*fo[i]
        for j in list(pos):
            p=pos[j];o,l,c,e=On[i,j],Ln[i,j],Cn[i,j],E_[i,j]
            if c!=c:continue
            if l<=p['stop'] and i!=i0:
                x=o if o<=p['stop'] else p['stop']
                if p['entry']==o and o<=p['stop']:x=p['stop']
                cash+=p['sh']*x*(1-cost_s)
                if log is not None:log.append((dates[p['d']],p['t'],dates[i],x/p['entry']-1,p['sh']*x/p['inv']-1,'stop'))
                del pos[j];continue
            p['last']=c;p['hi']=max(p['hi'],c);tr=trail2 if (trail2 and p['trig']) else trail
            if c<e or c<=p['hi']*(1-tr):px_.add(j);continue
            for k,lv in enumerate(adds):
                if k not in p['trig'] and round(c/p['entry']-1,9)>=lv:p['trig'].append(k);pa.append((j,p['unit']*addk))
        if reg[i] and (gate is None or not gate[i]) and dates[i] in sigd:pb=[t for t in sigd[dates[i]] if col[t] not in pos or col[t] in px_]
        ps=float(share[i]);eq.append(cash+fu*fc[i]+sum(p['sh']*p['last'] for p in pos.values()))
    return pd.Series(eq,index=dates[i0:i1])
WT=F['proxy'].w.reindex(dates).fillna(0).to_numpy() if 'w' in F['proxy'] else None
def S(e):
    o=[]
    for a,b in((None,None),('2015','2020'),('2021','2026')):
        x=stats(e,a,b);o+=[x[0]*100,x[1]*100]
    return o
def line(nm,e):
    o=S(e);print(f"{nm:44s} 全{o[0]:6.1f}/{o[1]:6.1f} | 15-20{o[2]:6.1f}/{o[3]:6.1f} | 21-26{o[4]:6.1f}/{o[5]:6.1f}",flush=True);return o
