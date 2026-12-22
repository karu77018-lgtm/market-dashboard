exec(open('eng.py').read())
I=np.array([pos_of[d] for d in sig_all.date]);J=np.array([col[t] for t in sig_all.ticker])
def health(win=63,hor=10,rec=.015,lo=0.,mn=5,hold=True):
    s=np.zeros(n);k=np.zeros(n);ok=I+hor<n;r=np.full(len(I),np.nan);r[ok]=Cn[I[ok]+hor,J[ok]]/Cn[I[ok],J[ok]]-1;m=~np.isnan(r)
    np.add.at(s,I[m],r[m]);np.add.at(k,I[m],1);cs,ck=np.cumsum(s),np.cumsum(k);h=np.full(n,np.nan)
    a=np.arange(win+hor,n);kk=ck[a-hor]-ck[a-hor-win];z=kk>=mn;h[a[z]]=(cs[a-hor]-cs[a-hor-win])[z]/kk[z];return h,hyst(h,rec,lo)
assert (health()[1]==good).all()
rng=np.random.default_rng(1)
def draws(N,sp=.25,seed=1):
    r=np.random.default_rng(seed);o=[]
    for _ in range(N):
        u=lambda x,p=sp:x*(1+r.uniform(-p,p));o.append(health(int(round(u(63))),int(round(u(10))),u(.015,.5),r.uniform(-.005,.005),int(r.integers(4,8)))[1])
    return np.array(o)
fsh=lambda bad:np.where(full,1.,bad)
