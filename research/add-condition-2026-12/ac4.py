src=open('ac.py').read();exec(src[:src.index("if __name__=='__main__':")])
vc=Z['vc'];ok=np.isfinite(C)
for sn in S:
    q=S[sn];I,J=q.i.to_numpy(),q.j.to_numpy();print('X',sn)
    for n,b in {'今':ok,'0.9以下':(vc<=.9)&ok,'0.9超':(vc>.9)&ok,'0.8以下':(vc<=.8)&ok,'1.0以下':(vc<=1.)&ok,'0.95以下':(vc<=.95)&ok,'0.85以下':(vc<=.85)&ok}.items():print('X  ',n,sh(q,go(I,J,fu(b))))
    for n,b in {'今':ok,'0.9以下':(vc<=.9)&ok}.items():
        R,A,k,d=go(I,J,fu(b));print('X    足した回の下位',n,np.percentile(A[k>0],[5,10,25,50]).round(2),'-1R以下の割合',round((A[k>0]<=-1).mean()*100),'一番悪い',round(np.nanmin(R),1),'合計-2R以下',round((R<=-2).mean()*100,1))
M=pd.read_pickle('my.pkl');M=M[(M.v==3)&(M.skip!=True)&(M.ad>0)&M['gt'].notna()];TL=list(T);tot={0:[],1:[]}
ds=[str(x.date()) for x in idx]
for _,x in M.sort_values('at').iterrows():
    if x.s not in TL or x.d0 not in ds:print('X なし',x.s,x.d0);continue
    j=TL.index(x.s);e=ds.index(x.d0);op=O[e,j];xp=op*1.001*(1+x.pct/100);lv=[]
    for z in(.1,.2):
        for t in range(e,e+int(x.days)+1):
            if round(float(C[t,j]/op-1),9)>=z:
                if t+1<=e+int(x.days):a=(xp/(O[t+1,j]*1.001)-1)/.08;lv.append((round(z*100),round(float(vc[t,j]),2),round(float(a),2)));
                break
    for z,v,a in lv[:int(max(x.ad,1))]:tot[int(v<=.9)].append(a)
    print('X',x.s,x.d0,'記録の足し',round(x.r-x['gt']/.08,2),lv)
for k,n in((1,'0.9以下'),(0,'0.9超')):print('X',n,len(tot[k]),'合計',round(sum(tot[k]),2),'プラス',sum(a>0 for a in tot[k]),sorted(tot[k]))
