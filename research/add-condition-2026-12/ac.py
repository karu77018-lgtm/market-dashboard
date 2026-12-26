src=open('wt.py').read();exec(src[:src.index("SETS={")].replace("del EL;gc.collect()","gc.collect()"))
import glob
l3=ctypes.CDLL('./sim3.so');U=P(np.uint8);Dd=ctypes.c_double;Ii=ctypes.c_int
l3.run.argtypes=[Ii,P(np.int32),P(np.int32),Ii]+[P(np.float64)]*5+[P(np.float64),U,U,Dd,Dd,Dd,Dd,Ii,Dd,Ii,P(np.float64),P(np.float64),P(np.int32),P(np.int32)]
ALL=np.ones((K,N),np.uint8);fu=lambda b:np.ascontiguousarray(np.broadcast_to(b,(N,K)).T.astype(np.uint8))
def go(I,J,p1=ALL,p2=None,x1=.1,x2=.2,s1=1.,s2=1.,W=0,keep=-9.,sm=0):
    n=len(I);p2=p1 if p2 is None else p2;R=np.empty(n);A=np.empty(n);k=np.empty(n,np.int32);d=np.empty(n,np.int32);l3.run(n,np.asarray(I,np.int32),np.asarray(J,np.int32),N,*AR,w0,p1,p2,x1,x2,s1,s2,W,keep,sm,R,A,k,d);return R,A,k,d
VV=np.full((N,K),np.nan,np.float32);ti={t:k for k,t in enumerate(T)}
for fn in glob.glob('raw/*.pkl'):
    for t,x in pickle.load(open(fn,'rb')).items():
        if t in ti:VV[:,ti[t]]=x.Volume.reindex(idx).to_numpy(np.float32)
E=pd.read_pickle('nc.pkl');sf=(1<<3)|(1<<4);S={'本命':E[E.cd==0],'本命+黄':E[(E.cd&~sf)==0],'赤1つ':E[((E.cd&~sf)!=0)&(E.n<=1)]}
pc=np.vstack([C[:1]*np.nan,C[:-1]]);v50=pd.DataFrame(VV).rolling(50).mean().to_numpy(np.float32);vr=VV/v50
tr=np.fmax(H-L,np.fmax(abs(H-pc),abs(L-pc)));atr=pd.DataFrame(tr).ewm(alpha=1/14,adjust=False).mean().to_numpy(np.float32);AX=(C/Z['m50']-1)/(atr/C);cl=(C-L)/np.maximum(H-L,1e-9)
sd=(C<pc)&(vr>=1)&(H>L)&(cl<=.4);SD=pd.DataFrame(sd.astype(np.float32)).rolling(25).sum().to_numpy(np.float32);chg=C/pc-1
QE=pd.Series(QC).ewm(span=21,adjust=False).mean().to_numpy();QH=QC>=.95*pd.Series(QC).rolling(252).max().to_numpy()
hi20=pd.DataFrame(H).rolling(20).max().shift(1).to_numpy();hi5=pd.DataFrame(H).rolling(5).max().shift(1).to_numpy();e21=pd.DataFrame(C).ewm(span=21,adjust=False).mean().to_numpy(np.float32);e10=pd.DataFrame(C).ewm(span=10,adjust=False).mean().to_numpy(np.float32)
lq=Z['liq'].astype(bool);BR=(((lq&(C>Z['m50'])).sum(1)/np.maximum(lq.sum(1),1))>=.5)[:,None]
F_={'出来高が平均以上':vr>=1,'出来高1.5倍以上':vr>=1.5,'出来高が平均未満':vr<1,'高値引け(値幅の上半分)':cl>=.5,'当日+5%未満':chg<.05,'当日+3%未満':chg<.03,'50日線からATR6未満':AX<6,'ATR8未満':AX<8,'ATR10未満':AX<10,'ATR6以上':AX>=6,'売り抜け3回以下':SD<=3,'QQQが200日線の上':REG[:,None],'QQQが21EMAの上':(QC>QE)[:,None],'QQQが高値5%以内':QH[:,None],'50日線上が半分以上':BR,'値幅縮小0.9以下':Z['vc']<=.9,'値幅1.1以下':Z['vc']<=1.1,'RS189上位10%':Z['rsp']>=90,'代金上位5%':Z['dvp']>=95,'52週高値を更新':C>=.99*Z['hi'],'20日高値を終値で更新':C>hi20,'21EMAから8%以内':C/e21<1.08}
yy=np.asarray(yr)
def sh(q,o,b=None):
    R,A,k,d=o;y=yy[q.i];h=k>0;x=A[h];yh=y[h];m=lambda z:z.mean() if len(z) else 0
    s=np.sort(x)[::-1];return f"全体{np.nanmean(R):+.2f}(前{np.nanmean(R[y<=2020]):+.2f} 後{np.nanmean(R[y>2020]):+.2f}) 足した{h.sum():3d}件 平均{m(x):+.2f}(前{m(x[yh<=2020]):+.2f} 後{m(x[yh>2020]):+.2f}) プラス{(x>0).mean()*100 if len(x) else 0:.0f}% 3抜き{m(s[3:]):+.2f}"
if __name__=='__main__':
    for sn in('本命+黄','赤1つ'):
        q=S[sn];I,J=q.i.to_numpy(),q.j.to_numpy();print('\n#####',sn,len(q));o0=go(I,J);print('今',sh(q,o0));print('なし',sh(q,go(I,J,x1=99,x2=99)))
        print('-- 届いた日にこの条件を満たす時だけ足す（満たさなければ足さない）')
        for n,b in F_.items():print(f'  {n:<16}',sh(q,go(I,J,fu(b&np.isfinite(C)))))
        d=o0[3];A=o0[1];h=o0[2]>0
        for a,b in((0,3),(4,8),(9,15),(16,30),(31,999)):
            m=h&(d>=a)&(d<=b);print(f'  +10%まで{a}〜{b}日',m.sum(),round(A[m].mean(),2) if m.any() else 0,'プラス',round((A[m]>0).mean()*100) if m.any() else 0)
    q=S['本命+黄'];I,J=q.i.to_numpy(),q.j.to_numpy()
    print('\n-- 届いたあと、条件が出るのを待って足す（本命+黄）')
    for n,b in {'押し(10EMAまで下げる)':L<=e10*1.005,'押し(21EMA3%以内)':C<=e21*1.03,'前日より下げた日':chg<0,'値幅縮小0.9以下':Z['vc']<=.9,'値幅縮小＋出来高減':(Z['vc']<=.95)&(Z['vd']<=.9),'5日高値を抜く':C>hi5}.items():
        for W in(5,10,20):print(f'  {n} {W}日以内',sh(q,go(I,J,fu(b&np.isfinite(C)),W=W,keep=.05)))
    print('\n-- 足したあとの損切り')
    for sn in S:
        q=S[sn];I,J=q.i.to_numpy(),q.j.to_numpy()
        for m,n in((0,'そのまま'),(1,'最初の買値へ'),(2,'足した値−8%'),(3,'平均の買値へ'),(4,'2か買値の高い方')):print(f'  {sn} {n}',sh(q,go(I,J,sm=m)))
    print('\n-- 金額と回数');q=S['本命+黄'];I,J=q.i.to_numpy(),q.j.to_numpy()
    for n,o in {'1:1:1(今)':{},'半分ずつ':dict(s1=.5,s2=.5),'1→半分':dict(s2=.5),'半分→1':dict(s1=.5),'+10だけ':dict(x2=99),'+5%と+10%':dict(x1=.05,x2=.1),'+5%だけ':dict(x1=.05,x2=99),'+15%だけ':dict(x1=.15,x2=99),'+8%と+16%':dict(x1=.08,x2=.16),'+15%と+30%':dict(x1=.15,x2=.3)}.items():
        for sn in('本命','本命+黄'):
            z=S[sn];print(f'  {n:<10} {sn}',sh(z,go(z.i.to_numpy(),z.j.to_numpy(),**o)))
