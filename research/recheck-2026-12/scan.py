exec(open('eng.py').read())
A=pd.read_pickle('A.pkl');B=A[A.cur&(A.date<='2026-12-18')].reset_index(drop=True)
def sd(b,by='rs189',asc=False):return {d:g.sort_values(by,ascending=asc).ticker.tolist() for d,g in b.groupby('date')}
def T(b,**k):
    o=S(go(rule,sigd=sd(b),**k));return np.array([o[0],o[2],o[4],o[1]])
b0=T(B);rng=np.random.default_rng(0)
if __name__=='__main__':
    print('基準',b0.round(1));ctl={}
    for sh in(.2,.33,.5,.67):
        R=np.array([T(B[rng.random(len(B))>=sh]) for _ in range(150)]);ctl[sh]=R;print('ランダム除外',sh,np.percentile(R,[10,50,90],axis=0).round(1).tolist(),flush=True)
    fe=[c for c in B.columns if c not in('date','ticker','ret','good','reg','cur')];rows=[]
    for f in fe:
        for sh in(.2,.33,.5,.67):
            for side in('高い側','低い側'):
                q=B[f].quantile(1-sh if side=='高い側' else sh);k=~(B[f]>q) if side=='高い側' else ~(B[f]<q)
                r=T(B[k]);R=ctl[sh];rows.append((f,side+'を除外',sh,q,*r.round(1),(R[:,1]<r[1]).mean(),(R[:,2]<r[2]).mean(),(R[:,0]<r[0]).mean()))
    Z=pd.DataFrame(rows,columns='f side sh cut all h1 h2 dd p1 p2 p'.split());Z.to_pickle('scan.pkl')
    Z['m']=Z[['p1','p2']].min(axis=1);print(Z.sort_values('m',ascending=False).head(40).to_string())
    print(Z.groupby(['f','side']).m.mean().sort_values(ascending=False).head(15))
